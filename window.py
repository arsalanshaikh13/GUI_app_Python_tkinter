import os
import datetime
import requests
import urllib.parse
import helpers
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("TkAgg",force=True)
import matplotlib.pyplot as plt


from tkinter import  (messagebox,ttk, StringVar, IntVar, Label,
                     Toplevel, Entry, Frame, LabelFrame, TclError, Text)
from helpers import (clr_var, make_button_light, make_button_dark, config_change,make_entry,
                    image_widget, check_market_time, dollar_format,round_format,
                    option_menu, date_entry,scroll_bar,customize_treeview )
from models import (query_transaction, query_portfolio_all,query_search_transaction,
                    query_portfolio_table)
from operator import  itemgetter
from functools import  partial
from sqlite3 import connect
from contextlib import closing
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.path import Path
from matplotlib.lines import Line2D
from matplotlib import style
style.use("seaborn")
from dotenv import load_dotenv
load_dotenv()



def confirmation_message(type,value, symbol="", widget=None):
    """displays confirmation dialog box to confirm transaction"""
    if symbol:
        message_string = f"Do you want to {type} {value} shares of  {symbol}?"
    else:
        message_string = f"Do you want to {type} amount of  {value} {symbol}?"
    response = messagebox.askokcancel("Confirm Transaction", message_string, 
                                        parent=widget)

    return response

class Transaction_modal:
    """ creates and show transaction windows for buy,sell,add money,redeem money,get quote"""

    def __init__(self, mster, title, labeltext, btntext, shares=None,quit_handler_func=None) :
        # set the color variables and font sizes that follows helpers.clr_var value
        # which is set as per mode of the app
        # mode of the app is set either default from login 
        # or when user changed the color mode of the app in dashboard
        global clr_var
        clr_var = helpers.clr_var

        self.mster = mster
        self.transaction_modal = Toplevel(self.mster,name="transaction_modal",  bg=clr_var['frm_bg'])
        # the x,y coordinate and width and height of the dashboard window and
        x,w = self.mster.winfo_x(),self.mster.winfo_width()
        y,h = self.mster.winfo_y(),self.mster.winfo_height()
        # always show the transaction modal w.r.t to root dashboard window's position
        # to always show it in the center of the app
        self.transaction_modal.geometry(f"350x300+{x+int(w/4)}+{y+int(h/4)}") 
        # prevent expansion of transaction modal
        self.transaction_modal.resizable(0,0) 

        # remove the window manager decoration ie minimize,maximize and close button
        self.transaction_modal.overrideredirect(True)
        # raise the transaction_modal in the stack order and to map on the screen above root dashboard window
        self.transaction_modal.after_idle(self.transaction_modal.lift)

        # track after id of .after callbacks for removing the display flash message for errors
        #  to prevent clashing of multiple after callbacks
        self.after_id = None

        self.transaction_modal.title(title)
        self.transaction_modal.bind("<Alt-F4>",self.quit_modal)

        #disable the root dashboard window to not take any clicking,keypress event on them
        self.mster.attributes("-disabled", True)
        # slightly make the root dashboard window transparent in order to highlight the transaction modal
        self.mster.attributes("-alpha", 0.88)

        # frame for close button
        self.close_frm = Frame(self.transaction_modal,bg=clr_var['frm_bg'])
        self.close_frm.pack(fill="x")
        self.close_btn = make_button_light(self.close_frm,"X",func=self.quit_modal)
        self.close_btn.pack(side="right",padx=5)
        tooltip = ToolTip(self.close_btn, text = "Close")

        # frame containing all widgets 
        self.trans_frame = Frame(self.transaction_modal,name="trans_frame", 
                                 bg=clr_var['wgt_bg'],width=270,height=180)
        self.trans_frame.pack(expand=1)
        self.trans_frame.pack_propagate(0)

        self.trans_title = Label(self.trans_frame, text=title, font=clr_var['fontS14'],
                                 bg=clr_var['wgt_bg'],fg=clr_var['ttl_fg']).pack(pady=(10,0))
        
        # variable to track the input from the user for transaction
        self.trans_symbol = StringVar()
        self.trans_value = IntVar()

        # this label will show incase of error
        self.error_label = Label(self.trans_frame, text="error", width=30, bg="red",fg="white")

        if "Add" in title or "Redeem" in title:
            make_entry(self.trans_frame,text=self.trans_value,
                        message = "Enter amount...",title=btntext,func=self.lookup)


        elif "Sell" in title: # show the dropdown option menu
            if not shares:
                self.flash_message(self.trans_frame,
                                   message="You don't have sufficient shares to sell. Please buy the shares to sell")

            # create style object to add styles to ttk widgets and select theme
            style_widget = ttk.Style()

            # customized option_menu that matches the theme of the app
            self.trans_menu = option_menu(style_widget,self.trans_frame,"Select Share",
                                          shares, trace_var=self.trans_symbol )
            self.trans_menu.pack(pady=10)

        else:
            if "Buy" in title:
                make_entry(self.trans_frame,text=self.trans_symbol,
                            message = "Enter symbol...",)
            else:
                # entry to get quote for the user
                self.quote_modal_entry = make_entry(self.trans_frame,text=self.trans_symbol,
                                                    message = "Enter symbol...",title=title,func=self.lookup)


        if "Buy" in title or "Sell" in title:
            make_entry(self.trans_frame,text=self.trans_value,
                        message = "Enter quantity...",title=title,func=self.lookup)
            self.trans_frame['height'] = 220


        
        transaction_btn = make_button_dark(self.trans_frame,btntext,func=lambda :self.lookup(btntext))
        transaction_btn.pack(pady=10)

        # set self.lookup value to None in to send None value back to dashboard 
        # when user opens and closes the transaction modal without actaully doing any transaction
        self.lookup_value = None


        # grab_set direct all the keyboard and mouse events to transaction modal
        # and grab_set always keeps the transaction_modal on top of the root dashboard window
        self.transaction_modal.grab_set()
        # force all the events to transaction modal
        self.transaction_modal.focus_force()

        self.transaction_modal.bind("<FocusOut>", lambda event:self.transaction_modal.focus_set())

        

    def flash_message(self,frame, message="Error!", fg="red"):
        """Display message on errors """
        flash_label = Label(frame, text=message, bg=clr_var['wgt_bg'], fg=fg,font=clr_var['fontS11b'],
                                    width=28,wraplength=260, justify="center")
        flash_label.pack()
        flash_label.focus_set()
        # cancel previous after callbacks to make new after callbacks and set after id to none
        if self.after_id :
            flash_label.after_cancel(self.after_id)
            self.after_id = None
        # destroy the flash label after 3 seconds
        self.after_id = flash_label.after(3000, flash_label.destroy )

    
    def quit_modal(self,*args):
        """ releases the grab from transaction modal,enables the root dashboard window and 
            destroys the transaction_modal toplevel window"""
        # release the grab to make root dashboard window received the mouse and keyboard events
        # root dashboard window won't work until grab_release from transaction modal
        self.transaction_modal.grab_release()
        # enable the root dashboard window and make it fully opaque and visible
        self.mster.attributes("-disabled", False)
        self.mster.attributes("-alpha", 1)

        self.mster.focus_set()
        self.transaction_modal.destroy()


    def lookup(self, *args):
        """Look up quote for symbol."""
        # set the focus on the transaction modal when user does the transaction 
        # to remove focus from all other widgets to present original state of modal for next transaction 
        self.transaction_modal.focus_set()
        
        if "Enter symbol..." in  self.trans_symbol.get()  :
            error_message = "Please enter the symbol"
            self.flash_message(self.trans_frame,message=error_message)
            return False
        elif "Select Shares" in self.trans_symbol.get():
            error_message = "Please select the shares"
            self.flash_message(self.trans_frame,message=error_message)
            return False
        # check number value for all the transactions except getting quote of the share
        try:
            if "Add" in args or "Redeem" in args:
                error_message="Amount should be a positive number"
                amount = self.trans_value.get()
                if amount > 0:
                    # ask for confirmation of transaction before proceeding further
                    response = confirmation_message(args[0],amount, widget=self.transaction_modal)
                    if not response:
                        return 

                    self.lookup_value = amount
                    # destroy the transaction modal after the user has confirmed the transaction in 
                    # confirmation dialog box and has entered valid details to proceed 
                    # further in transaction in dashboard window
                    self.quit_modal()
                    return True

                else:
                    raise ValueError("Amount should be a positive number")        
            # for buy and sell transactions
            elif  "Buy" in args or "Sell" in args:
                error_message= "Quantity should be a positive number"
                qty = self.trans_value.get()

                if qty > 0 :
                    response = confirmation_message(args[0],qty, self.trans_symbol.get().upper(),
                                                    widget=self.transaction_modal)
                    if not response:
                        return False
                else:
                    raise ValueError("Quantity should be a positive number")
            
        # IntVar returns TclError when wrong number is not entered in the entry
        # ValueError when number is less than 0
        # all float value will be converted to int by IntVar
        except (TclError,ValueError) as e:
            self.flash_message(self.trans_frame,message=error_message)
            return False

        # get the quote and share details from iexcloud api
        try:
            api_key = os.environ.get("API_KEY")
            url = f"https://cloud.iexapis.com/stable/stock/{urllib.parse.quote_plus(self.trans_symbol.get())}/quote?token={api_key}"
            response = requests.get(url)
            # checks for HTTP status codes
            response.raise_for_status()            
        
        except (requests.exceptions.HTTPError ) as e:
            # error name to show when the api link fails

            error_message = "Please enter valid company symbol"
            self.flash_message(self.trans_frame,message=error_message)
            self.trans_symbol.set("Enter Symbol...")  

            return False
        # display error message when internet connection if off and there is slow internet connection
        except (requests.exceptions.ConnectionError,requests.exceptions.Timeout,requests.RequestException) as e:
            self.flash_message(self.trans_frame,message="Connection Timed Out. Please check your Internet connection")
            return False

        # Parse response
        try:

            quote = response.json()

            if "Quote" not in args[0]: 
                self.lookup_value =  {
                "qty": self.trans_value.get(),
                "name": quote["companyName"],
                "price": float(quote["latestPrice"]),
                "symbol": quote["symbol"]
                }

                # close the top level window
                self.quit_modal()
                return True
            else:
                self.lookup_value =  {
                "name": quote["companyName"],
                "price": float(quote["latestPrice"]),
                "symbol": quote["symbol"]
                }

                # clear all the entries in the quote frame entry and insert the message 
                # in order to show the frame just like a newly opened frame in transaction modal
                self.quote_modal_entry.delete(0, "end")
                self.quote_modal_entry.insert(0,"Enter symbol...")
                self.trans_frame.pack_forget()

                # make the frame to show the quote for the share
                self.show_quote_frame = Frame(self.transaction_modal, bg=clr_var['wgt_bg'])
                self.show_quote_frame.pack(expand=1)

                self.display_quote = Label(self.show_quote_frame,text=f"{self.lookup_value['name']} price is {dollar_format(self.lookup_value['price'])}",\
                                            font=clr_var['fontS13'],wraplength=150, justify="center", width=20,
                                            height=5, bg=clr_var['wgt_bg'], fg=clr_var['btn_font_fg'])
                self.display_quote.pack() 
                def back_frame():
                    # since show_quote_frame is being created in the function itself in order
                    # to show the quote value of a particular share everytime
                    # destroy the show_quote_frame to remove all the contents 
                    # of the shown quote when going to back to get quote window 
                    # so that next time another user requests another quote make another show_quote_frame from scratch
                    self.show_quote_frame.destroy()
                    self.trans_frame.pack(expand=1)
                    return True

                back_btn = make_button_dark(self.show_quote_frame,"Back",back_frame)
                back_btn.pack(pady=10)
                return True

            # typeerror will mostly arise due to Nonetype values in the
            #  float() because quote["latestPrice"] will be none because company 
            # is off the market ie delisted
        except TypeError as e:
            self.flash_message(self.trans_frame,message="Company is delisted from the market")
            return False

        except  TclError as e:
            self.flash_message(self.trans_frame,message="Error please contact customer care")
            return False

    def __repr__(self) :
        return f" Transaction_modal {self.transaction_modal.title.__name__}"

def lookup_latest( symbol):
    """get the  quote price for  share symbol
       from the iexcloud api"""

    api_key = os.environ.get("API_KEY")
    url = f"https://cloud.iexapis.com/stable/stock/{urllib.parse.quote_plus(symbol)}/quote?token={api_key}"
    
    # timeout for 2 seconds to check if the api is sending the data or not 
    # and also to check if the internet connection is on or not
    # this timeout limits the time to wait for the response and 
    # also reduces the time for app to wait because of join() function
    # (if we don't use join the fatal python error will happen)
    # thereby not causing any app freeze when trying to close the app 
    # because threads are effectively only waiting for 2 seconds for response 
    # and then give up thereby showing the error window as soon as the internet connection is off
    # because threads are waiting for the responses concurrently
    # so each thread is wait for 2 seconds together in different thread 
    # so in 2 seconds we get error results
    # no need for try except block because we actually want to 
    # capture the exceptions in the dashboard window to check for any errors
    #  during connections in the threads in dashboard window
    response = requests.get(url,timeout=2)
    response.raise_for_status()

    quote = response.json()
    
    return {
                "name": quote["companyName"],
                "price": quote["latestPrice"],
                "symbol": quote["symbol"]
            }

class ToolTip:
    '''
    It creates a tooltip for a given widget as the mouse goes on it.

    see:

    http://stackoverflow.com/questions/3221956/
           what-is-the-simplest-way-to-make-tooltips-
           in-tkinter/36221216#36221216

    http://www.daniweb.com/programming/software-development/
           code/484591/a-tooltip-class-for-tkinter

    - Originally written by vegaseat on 2014.09.09.

    - Modified to include a delay time by Victor Zaccardo on 2016.03.25.

    - Modified
        - to correct extreme right and extreme bottom behavior,
        - to stay inside the screen whenever the tooltip might go out on
          the top but still the screen is higher than the tooltip,
        - to use the more flexible mouse positioning,
        - to add customizable background color, padding, waittime and
          wraplength on creation
      by Alberto Vassena on 2016.11.05.

      Tested on Ubuntu 16.04/16.10, running Python 3.5.2

    TODO: themes styles support
    '''

    def __init__(self, widget,
                 *args,
                 pad=(5, 3, 5, 3),
                 text='widget info',
                 waittime=400,
                 wraplength=250):
        global clr_var
        clr_var = helpers.clr_var

        self.waittime = waittime  # in miliseconds, originally 500
        self.wraplength = wraplength  # in pixels, originally 180
        self.widget = widget
        self.text = text
        self.widget.bind("<Enter>", self.onEnter, add="+")
        self.widget.bind("<Leave>", self.onLeave, add="+")
        self.widget.bind("<ButtonPress>", self.onLeave, add="+")
        self.pad = pad
        self.after_id = None
        self.tooltip_window = None

    def onEnter(self, event=None):
        # since user enter multiple times on the widget 
        # ie. user hover through the mouse over a widget(for some time)
        #  user trigger multiple .after calls and if there is no unschedule/after_cancel
        #  those scheduled calls the tooltip window remains forever until the those 
        # .after timed calls get completely executed

        self.schedule()

    def onLeave(self, event=None):
        # cancel any scheduled .after calls
        self.unschedule()
        self.hide()

    def schedule(self):
        """  delays appearance of tooltip for some time
            after user hovers over the widget"""
        # cancel previous tooltips .after calls
        self.unschedule()
        self.after_id = self.widget.after(self.waittime, self.show)

    def unschedule(self):
        id_ = self.after_id
        self.after_id = None
        if id_:
            self.widget.after_cancel(id_)

    def show(self):
        def tip_pos_calculator(widget, label, *args,
                               tip_delta=(10, 5), pad=self.pad):

            w = widget
            # getting widget sizes in pixels on the screen for which tooltip is created 
            s_width, s_height = w.winfo_screenwidth(), w.winfo_screenheight() 
            
            #getting the min sizes of labels
            width, height = (pad[0] + label.winfo_reqwidth() + pad[2],  
                             pad[1] + label.winfo_reqheight() + pad[3])

            # position of the widget relative to root window in x,y coordinates
            wgt_root_x, wgt_root_y = w.winfo_rootx(), w.winfo_rooty() 
            # starting point/edge of toplevel relative(delta) to mouse position
            x1, y1 = wgt_root_x + widget.winfo_width()/2  , wgt_root_y + widget.winfo_height()/1.13 
            # end point/edge of toplevel rectangle
            x2, y2 = x1 + width, y1 + height 
            
            #  calculations for when application is fullscreen
            # change_value edge of tooltip rectangle and widget screensize
            x_delta = x2 - s_width
            if x_delta < 0:
                x_delta = 0
            y_delta = y2 - s_height
            if y_delta < 0:
                y_delta = 0

            # tooltip is offscreen when delta change_values are not equal to 0
            offscreen = (x_delta, y_delta) != (0, 0)
            
            # in offscreen condition position the tooltip as per root position of the widget on the screen
            if offscreen:
                if x_delta:
                    x1 = wgt_root_x 

                if y_delta:
                    y1 = wgt_root_y 
            # tooltip is offscreen out on the top in y direction
            offscreen_again = y1 < 0  

            if offscreen_again:
                # No further checks will be done.

                # TIP:
                # A further mod might automagically augment the
                # wraplength when the tooltip is too high to be
                # kept inside the screen.
                y1 = 0

            return x1, y1

        # creates a toplevel window
        self.tooltip_window = Toplevel(self.widget)

        # Leaves only the label and removes the app window decorations
        self.tooltip_window.wm_overrideredirect(True)

        win = Frame(self.tooltip_window,
                       background=clr_var['btn_font_fg'],
                       )
        label = Label(win,
                          text=self.text,
                          justify="left",
                          font = clr_var['fontS9'],
                          background=clr_var['wgt_bg'],
                          fg = clr_var['btn_font_fg'],
                          wraplength=self.wraplength)

        pad = self.pad
        label.grid(padx=0.5,ipadx=pad[1],
                   pady=0.5,ipady=pad[1],
                   sticky="nsew")
        win.grid()

        x, y = tip_pos_calculator(self.widget, label)

        self.tooltip_window.wm_geometry("+%d+%d" % (x, y))

    def hide(self):
        if self.tooltip_window:
            self.tooltip_window.destroy()
         # make the tooltip to point to None in order to reduce the reference count 
         # for toplevel window for tooltip
        self.tooltip_window = None

class Table_data:
    """ shows the transaction history and portfolio records"""
    def __init__(self, mster, title,current_price_list_from_thread=[],height=10,user_id=0) :
        global clr_var
        clr_var = helpers.clr_var

        # create a topLevel window to show the table
        self.mster = mster
        self.user_id = user_id
        # get the current_price_list generated through function used in thread which request from the api,  
        # to use in portfolio table and charts
        self.current_price_list_from_thread = current_price_list_from_thread
        # toplevel window for showing table
        self.trans_history_modal = Toplevel(self.mster,bg=clr_var['frm_bg'])

        self.trans_history_modal.geometry("1000x600+50+50") 
        
        self.trans_history_modal.grab_set()
        self.trans_history_modal.title(title)

        self.height_treeview = height
        self.limit_no_of_rows_to_show = self.height_treeview

        # create a ttk style object to change the style options of ttk widgets
        self.style_widget = ttk.Style() 


        self.trans_history_frame = Frame(self.trans_history_modal,bg=clr_var['wgt_bg'])
        self.trans_history_frame.pack(expand=1)


        title_trans = Label(self.trans_history_frame,text=title,font=clr_var['fontS14'],
                                    bg=clr_var['wgt_bg'], fg=clr_var['ttl_fg'])
        title_trans.grid(row=0,columnspan=5,column=0,padx=10,pady=10,sticky="w")


        # text to display incase the table has no entries to show ie table is empty
        self.vacant_shares = Label(self.trans_history_frame,text="test",font=clr_var['fontS11'],
                                wraplength=300,justify="center",bg="white", fg=clr_var['ttl_fg'])


        self.select_row_no()


        self.create_page_buttons()

        self.create_history_table_widget(self.user_id,title)

        self.create_search_widgets(self.user_id,title)


        if "Portfolio" in title:
            # during new user registration the self.current_price list won't be updated 
            # as the user doesn't has any shares in his portfolio to look for the current price
            # so only start after callback when the user has some shares
            # in his portfolio to look for the current price and current value of and when the market is open
            if  self.current_price_list_from_thread and check_market_time():

                self.trans_history_modal.after(3000, self.reset_current_values)
            

    def select_row_no(self):
        """ creates option menu which shows no of row entries to show on the table"""
        frame_row_ht = Frame(self.trans_history_frame,bg=clr_var['wgt_bg'])
        frame_row_ht.grid(row=1,columnspan=2,column=0,padx=(10,0),sticky="w")
        row_change_label = Label(frame_row_ht,text="show",font=clr_var['fontS10'],
                                    bg=clr_var['wgt_bg'], fg=clr_var['btn_font_fg'])
        row_change_label.grid(row=0,column=0)

        def show_row(height_selected):
            """ changes the height of the treeview on the basis of height_selected value
                and also enables/disables next_btn"""
            self.height_treeview = height_selected
            self.limit_no_of_rows_to_show = self.height_treeview

            # when self.limit_no_of_rows_to_show < self.max_rows that means there is more data to 
            # show so enable the next button
            if  self.limit_no_of_rows_to_show < self.max_rows:
                self.next_btn['state'] = 'normal'

            # when self.limit_no_of_rows_to_show >= self.max_rows that means there is less data to 
            # show so disable the next button
            if self.limit_no_of_rows_to_show >= self.max_rows:
                self.next_btn['state'] = 'disabled'

            # change the height size of history treeview as per the height selected from the option menu
            self.history_tree['height'] = self.height_treeview

        row_nos_list = [5,10,15]
        row_change_nos = option_menu(self.style_widget,frame_row_ht,self.height_treeview,
                                        row_nos_list, func=show_row)
        row_change_nos.grid(row=0,column=1)

        row_change_label2 = Label(frame_row_ht,text="entries",font=clr_var['fontS10'],
                                    bg=clr_var['wgt_bg'], fg=clr_var['btn_font_fg'])
        row_change_label2.grid(row=0,column=2)


    def create_page_buttons(self):
        """ create next and previous buttons"""
        page_frame = Frame(self.trans_history_frame,bg=clr_var['wgt_bg'])
        page_frame.grid(row=1,columnspan=2,column=4,padx=(0,10),sticky="e")


        self.prev_btn = make_button_light(page_frame," < Prev",
                                          func=lambda btn="prev":self.paginate_entry(btn))
        self.prev_btn['state'] = 'disabled'
        self.prev_btn.grid(row=0,column=1, padx=5)

        self.next_btn = make_button_light(page_frame,"Next > ",
                                          func=lambda btn="next":self.paginate_entry(btn))
        self.next_btn.grid(row=0,column=2,padx=5)



    def create_history_table_widget(self, user_id, title):
        """ create table for transaction history or portfolio history"""
        if "Portfolio" in title:
            # trans_history is already in descending order by share_owned 
            # as in function below query is group by in descending order by share owned 
            trans_history = query_portfolio_all(user_id=user_id)
            columns = ( 'share_id', 'company_symbol', 'company_name', 
                        'share_owned', 'current_price', 'current_value')
            # max rows are the max no of entries that can be shown by the table 
            self.max_rows = len(trans_history)

        else:
            # trans_history is in descending order showing the latest transaction first 
            # in the function below query the order is set to be descending based on transaction time in 
            trans_history = query_transaction(user_id=user_id)
            columns = ( 'share_id', 'company_symbol', 'company_name', 'share_price', \
                        'quantity', 'total_cost', 'transaction_type', 'transaction_time')
            # max rows are the max no of entries that can be shown by the table 
            self.max_rows = len(trans_history)


        self.tree_frame = Frame(self.trans_history_frame)
        self.tree_frame.grid(row=2,columnspan=5,column=0, padx=10,pady=10,sticky="w")
        self.history_tree = ttk.Treeview(self.tree_frame, columns=columns, 
                                          height=self.height_treeview, show="headings", 
                                          selectmode="extended")
        # makes the custom treeview style as per the theme of the app                             
        customize_treeview(self.style_widget,self.history_tree)

        for colm in columns:
            if colm in ['share_owned', 'current_price', 'current_value']: 

                self.history_tree.column(colm, width=105, minwidth=20,anchor='c')
                self.history_tree.heading(colm, text=colm.replace("_"," ").title(),anchor="c",\
                                          command=lambda _col = colm : self.sort_column(self.history_tree,_col, False))
                if colm == 'current_value':
                    for index,history in enumerate(trans_history):
                    
                        # initially the self.current price list will be empty when 
                        # because the current price list will be updating in the backround
                        # so when the self.current price list is empty then use the 
                        # values from database in order to always show the table every time 
                        # and never leave the table to blank by not providing empty data
                        # only update the list values when self .current price list is not empty
                        # here self.current_price list is not empty thus having the 
                        # latest values supplied by the daemon thread in dashboard
                        if len(self.current_price_list_from_thread) == len(trans_history):
                            for indxs,current_prices,current_values in self.current_price_list_from_thread:
                                if indxs == history[0]:
                                    # change the id number as index of enumerate to always show the list
                                    #  serially rather than showing their actual id in portfolio table
                                    history = self.format_values(history,title,index, 
                                                                 current_prices,current_values)

                                    break

                        # here self.current price list is empty so use databases value
                        else:
                            # append the values from the database to current price list to show on the chart
                            # otherwise the chart will have empty self.current_price_list_from_thread 
                            # which will throw exception when opening the chart window from the portfolio table
                            # since we are unpacking three values in the charts we have to append three values to the list
                            # the charts requires unformated integers instead of formatted strings
                            self.current_price_list_from_thread.append([history[0],history[-2],history[-1]])
                            
                            # show the values when user opens portfolio window 
                            # just after opening the app before the daemon thread has started running 
                            # and updating the self.current price list values
                            # at the start the show the user the previous sessions 
                            # stored values from the database because app is already storing the values 
                            # when user exits the app by updating the database with the latest value 
                            # at the time of exit
                            # at the start daemon thread has not updated self.current_price list 
                            # because of that the columns of current prices and values will show empty
                            history = self.format_values(history,title, index)

                        # insert the values in the treeview based on history list values 
                        # when the loop reaches the current_values column
                        row_type = 'evenrow' if index % 2 == 0 else 'oddrow'
                        self.history_tree.insert("",'end',values=history,tags=(row_type,))
            else:
                if colm == "share_id" :
                    width = 60
                elif colm == "quantity" or colm == "share_price" or colm == "total_cost":
                    width = 80
                elif colm == "company_name":
                    width = 200
                else:
                    width = 140
                self.history_tree.column(colm, width=width, minwidth=20, anchor="c")
                self.history_tree.heading(colm, text=colm.replace("_"," ").title(),anchor="c",\
                                          command=lambda _col=colm : self.sort_column(self.history_tree,_col, False))
                # only insert the values in the transaction_history table when the loop reaches this column
                if colm == 'transaction_time':
                    #insert values inside rows and columns
                    for index,history in enumerate(trans_history):
                        # get the formatted values to show on the transaction_history table
                        history = self.format_values(history,title)
                        row_type = 'evenrow' if index % 2 == 0 else 'oddrow'
                        self.history_tree.insert("",'end',values=history,tags=(row_type,))

        self.history_tree.pack(side='left',fill="both", expand=True)

        scrollbar = scroll_bar(self.style_widget,self.history_tree,self.tree_frame)
        scrollbar.pack(side='left', fill="y")
        # destroy the previously opened vacant share label everytime when user searches
        # if label not destroyed here then when user searches for wrong entry and then refreshes the table
        # the vacant label still shows
        self.vacant_shares.destroy()

        if not trans_history: 
            self.show_vacant_label(title)



    def format_values(self,value,title,*args, search_on_market_open=False ):
        """ show formatted values on transaction_history and 
            portfolio window and also during search and refresh functions anytime"""
        # convert tuple value into list value
        value = list(value)

        # since  current_price,current_values are not required to be shown during 
        # search and refresh functions, so don't format the values and provide the shrinked list
        # show the user the latest price during when user clicks on  search and refresh during
        #  market open timings, the latest price gets updated by the daemon thread
        # shrink list on search and refresh functions during market open timing for portfolio window
        if search_on_market_open:
            # args[0] is index
            value[0] = args[0] + 1
            return value[0:-2]

        if "Portfolio" in title  :
            # when market is opened and user browses through the app and 
            # opens the portfolio window then show the latest prices based on 
            # self.current_price list  which was updated by daemon thread instead of values from database
            if len(args)>1:
                # values from create_history_widget function
                value[-2] = args[1] # current_price
                value[-1] = args[2] # current_value

            # formats the value for create_history_widget function and
            # search and refresh function
            value[-2] = dollar_format(value[-2]) 
            value[-1] = dollar_format(value[-1]) 
            # inorder to serially put the share_ids in the portfolio instead of database ids
            value[0] = args[0] + 1
        else:
            # formats the values for transaction history table
            value[3] = dollar_format(value[3]) 
            value[5] = dollar_format(value[5]) 
            value[4] = f"{abs(value[4])}"
            value[-1] = datetime.datetime.strptime(value[-1], '%Y-%m-%d %H:%M:%S').strftime('%d-%m-%Y %H:%M:%S')

        return value

    def show_vacant_label(self, title):
        """for new user who has not done any transaction and does not has any shares in his portfolio
            and also when user's search results could not find the results
            show  the message label"""

        # when user does have any transactions or any shares in the portfolio
        # show the below messages at the start and also when user presses the refresh button
        if "Portfolio" in title:
                texts = "You don't have any shares in the Portfolio. Please buy shares to show here"
                length = 0.17
        else:
            texts = "You don't have any transactions to show. Please make a transaction to show here"
            length = 0.22

        # when database could not find the search results for user's query show the below message
        if hasattr(self,"search_btn"):
            if self.search_btn.cget('text') == "Search":
                texts = "Sorry, Could not find any search results"
                length = 0.34
        # remove previously created labels
        self.vacant_shares.destroy()
        self.vacant_shares = Label(self.trans_history_frame,text=texts,font=clr_var['fontS11'],
                            wraplength=600,justify="center",bg=clr_var['wgt_bg'], fg=clr_var['ttl_fg'])
        self.vacant_shares.place(relx=length,rely=0.5)

    def reset_current_values(self):
        
        # unpack current_price_list
        index,current_price, current_value = zip(*self.current_price_list_from_thread)
        index = list(index)
        # replace index values with symbols of share in order to match the condition with items below
        for i,shares in enumerate(query_portfolio_all(user_id=self.user_id)):
            if shares[0] == index[i]:
                index[i] = shares[1]

        # loop through all the children of the history_tree widget table
        for items in self.history_tree.get_children():
            # this algorithm works for single row , multiple rows and all rows in the treeview
            for ind,sym in enumerate(index):
                # get the values from treeview through items and check in the condition
                if self.history_tree.item(items)["values"][1] == sym:
                    # if the symbol in the history tree items matches the symbol in index list 
                    # then set the new share values for that symbol

                    self.history_tree.set(items, "current_price",dollar_format(current_price[ind])) 
                    self.history_tree.set(items, "current_value", dollar_format(current_value[ind]))
        # repeat the function after 3 seconds to constantly update the values of the portfolio when market is open
        # to show the latest values of the shares to the user
        # after is super useful in easier updation of the portfolio table and helps in avoid using
        # threads or asynchoronous programming to update the values
        self.trans_history_modal.after(3000, self.reset_current_values)


    def sort_column(self, treeview, _col, revrs):
        """ stores the actual value and IIDs from treeview children in the list
            and sorts the list to change the positions of items inside the list 
            and movesthe IIDS into index position on the basis of the items positions inside list 
            sort column algorithm implement is primarily based on

            https://stackoverflow.com/questions/1966929/tk-treeview-column-sort
            
            with modification done to the algorithm for convenience
            """

        if _col in ["id","quantity"]:
            # .set() returns the actual value at the particular IID in the particular column
            # actual value (id,quantity) and IID are then stored as tuple in the list
            # converting every numeric value to float helps in sorting the list later
            list_column = [(float(treeview.set(IIDs, _col)),IIDs) for IIDs in treeview.get_children()]
        # since share_price,total cost are formatted in dollar format 
        # so split the string to get the numeric value to convert to float for sorting
        elif _col in ["share_price", "total_cost"]:
            # actual value (share_price,total_cost) and IID are then stored as tuple in the list
            list_column = [(float(treeview.set(IIDs, _col).split("$")[1]),IIDs) for IIDs in treeview.get_children()]
        # list for all other columns which have string value
        else:
            list_column = [(treeview.set(IIDs, _col),IIDs) for IIDs in treeview.get_children()]

        # rearrange items in sorted positions
        # enumerate gives the index positions to move the IIDs
        # list_column is sorted on the valuess ie itemgetter(0)which are actual values(quantity,id,share_price,etc)
        for index, (valuess, IIDs) in enumerate(sorted(list_column, key=itemgetter(0), reverse=revrs)):
            row_type = 'evenrow' if index % 2 == 0 else 'oddrow'
            # the rows will always have alternate color even on sorted columns
            # because we are setting the tags here through .item methods
            treeview.item(IIDs, tags=(row_type,))
            # move the sorted IIDs/rows (which could anyvalue not necessarily in index positions values)
            #  to the index positions
            treeview.move(IIDs, "", index)

        #  reverse sort next time by
        # resetting the reverse bool to true and vice versa for further loops
        treeview.heading(_col, command=lambda _col=_col: self.sort_column(treeview, _col, not revrs))


    def create_search_widgets(self, user_id, title):

        self.search_frame = LabelFrame(self.trans_history_frame, text="Search Filter",bd=2,
                                         bg=clr_var['wgt_bg'],fg=clr_var['btn_font_fg'], borderwidth=2, )
        self.search_frame.grid(row=3,column=0,columnspan=3, padx=10, pady=(0,10),sticky="w")

        self.search_entry = Entry(self.search_frame,relief='flat',bg=clr_var['wgt_bg'],fg=clr_var['btn_font_fg'],
                                    insertbackground=clr_var['btn_font_fg'], width=20)
        def show_search_entry():
            """ removes the search table button and shows search entry to get input from user"""
            self.search_tbl_btn.grid_forget()
            self.search_entry.focus_set()
            self.search_entry.grid(row=0, column=0,padx=10, pady=10 )
            # change the search_btn text to search from refresh when user clicks on search table button
            #  which will show the entry widget for user input implying user wants to search for details
            self.search_btn.config(text="Search")

        self.search_tbl_btn = make_button_light(self.search_frame,"Search Table",show_search_entry)
        self.search_tbl_btn.grid(row=0, column=0,padx=10, pady=10 )

        if "Portfolio" not in title:
            self.search_start_label = Label(self.search_frame, text="Start date",fg=clr_var['btn_font_fg'],
                                            font=clr_var['fontS10'],bg=clr_var['wgt_bg'],)
            self.search_end_label = Label(self.search_frame, text="End date",font=clr_var['fontS10'],
                                            bg=clr_var['wgt_bg'],fg=clr_var['btn_font_fg'],)


            def show_dates_entry():
                self.search_date_btn.grid_forget()
                self.search_date_start.grid( row=0,column=2,padx=5, pady=5 )
                self.search_date_end.grid(row=0,column=4,padx=5, pady=5 )

                self.search_start_label.grid(row=0,column=1,padx=5, pady=5, sticky="e")
                self.search_end_label.grid(row=0,column=3,padx=5, pady=5, sticky="e")
                # change the search_btn text to search from refresh when user clicks on search date button
                #  which will show the entry widget for user input implying user wants to search for details
                self.search_btn.config(text="Search")
            # search_date_btn shows up at the start of opening of the table
            # when user clicks on search_date_btn the date entries then show up using show_dates_entry function    
            self.search_date_btn = make_button_light(self.search_frame,"Search Date",show_dates_entry)
            self.search_date_btn.grid(row=0, column=1,columnspan=2,padx=10, pady=10 )

        # buttons serves as refresh and search button because every 
        # time the  button is pressed the entries for current_price and current_value
        # gets vacant and the refreshed values is inserted into them for search and refresh both
        self.search_btn = make_button_dark(self.search_frame, "Refresh",
                                           lambda  title=title:self.search( title))

        self.search_btn.grid(row=0,column=5,padx=10, pady=5 )

        # make the show chart button only in portfolio window, 
        # make it in create_search_widgets function so that button appears
        #  along with other widgets in search history sequentially  and not appear afterwards
        if "Portfolio" in title:
            self.table_charts_btn = make_button_dark(self.trans_history_frame, "Show charts ",
                                                     self.charts_display, width=15)

            self.table_charts_btn.grid(row=3,column=4,padx=(0,10), pady=10 , sticky="e" )

        # create custom date_entry as per the theme of the app
        self.search_date_start = date_entry(self.style_widget,self.search_frame,
                                            func1=self.get_date_cal,
                                            func2=self.clear_dateentry)
        self.search_date_end = date_entry(self.style_widget,self.search_frame,
                                            func1=self.get_date_cal,
                                            func2=self.clear_dateentry)

        self.lookup_date_dict = {}


        # at the start when table shows set the offset to 0 
        # because no rows have been shown previously yet
        self.offset_rows_appeared_from_start = 0
        # at the start set the limit to height value because those no of rows
        #  are being shown in the table at the time
        self.limit_no_of_rows_to_show = self.height_treeview 

        # get all the children values in a separate list because 
        # history_tree children indexes change when moved in sort_column  or paginate_entry function
        # so in order to get the original indexes of IIDs of children
        # store the children in the separate list
        self.list_orig_children = [IIDs for IIDs in self.history_tree.get_children()]

    def charts_display(self):
        portfolio_charts_window = Table_charts(self.search_frame, "Portfolio Charts",
                                                self.current_price_list_from_thread,user_id=self.user_id)
        self.search_frame.wait_window(portfolio_charts_window.portf_charts_window)


    def paginate_entry(self,btn):
        """ shows the next or previous entry rows based on the button clicked by user"""
        if btn == "prev":
            change_value = self.offset_rows_appeared_from_start-self.limit_no_of_rows_to_show
            if change_value <= 0:
                self.offset_rows_appeared_from_start = self.limit_no_of_rows_to_show
                change_value = 0
            # list_rows through slice starts from the the change_value to only show unshown rows
            list_rows = [IIDs for IIDs in self.list_orig_children[change_value:]] 
            # update the offset values to keep tracking on  
            self.offset_rows_appeared_from_start -= self.limit_no_of_rows_to_show

        elif btn == "next":
            change_value = self.offset_rows_appeared_from_start + self.limit_no_of_rows_to_show

            list_rows = [IIDs for IIDs in self.list_orig_children[change_value:]]

            self.offset_rows_appeared_from_start += self.limit_no_of_rows_to_show


        for index, IIDs in enumerate(list_rows):
            row_type = 'evenrow' if index % 2 == 0 else 'oddrow'
            # change row color
            self.history_tree.item(IIDs, tags=(row_type,))
            # move the iids/rows in list_rows list to index position to show on the treeview
            self.history_tree.move(IIDs, "", index)
            # this condition checks that loop has reached the end of original list_orig_children list
            # meaning end of all the values of user's transaction or shares
            if IIDs == self.list_orig_children[-1]:
                for iids in self.history_tree.get_children()[len(list_rows):]:
                    # detach hides all the unnecessary rows from the table
                    # if detach is not used then table will show random iid/rows at the end of the table
                    self.history_tree.detach(iids)

        # checking for change_value for <= 0 is to make sure next time previous button should be disabled or not
        if change_value <=0:
            self.prev_btn['state'] = 'disabled'
        else:
            self.prev_btn['state'] = 'normal'
        # checking for change_value is to make sure next time next button should be enabled or not
        if change_value >= self.max_rows:
            self.next_btn['state'] = 'disabled'
        else:
            self.next_btn['state'] = 'normal'


    def clear_dateentry(self,event,temp_entry):
        # clear any dates when user presses backspace
        temp_entry.delete(0,'end')
        # set validate to focusin so that calendar only shows date 
        # when date_entry has focus and not otherwise
        temp_entry.configure(validate="focusin")

    def get_date_cal(self,event,temp_entry):
        """ gets the selected date from the calendar and convert into format required to query database"""

        # create calendar using Toplevel window and
        # dateentry .get_date() returns datetime object of the selected date in the calendar window
        # so convert it into the format required for the query in the database
        date_string = datetime.datetime.strftime(temp_entry.get_date(), "%Y-%m-%d")
        
        # add datestring to lookup dict for search function
        # using dict is helpful because even user selects the date multiple times
        #  the key will remain same and values will get overwritten 
        #  so dict won't expand on multiple date selection by the user for same dateentry
        self.lookup_date_dict[temp_entry._name] = date_string


    def search(self,title):
        """ searches for share details entered or not entered by the user on the entries"""
        if "Portfolio" not in title:
            # when one of  the date_entry is empty then clear the lookup_date dict
            # in order to show the full table to the user always
            # when user wants to search for transaction details user has to enter both the dates for specific search result
            if (not self.search_date_start.get() or not self.search_date_end.get()):
                self.lookup_date_dict.clear()

        lookup_record = {"search":None, "lookup_date_dict":None }
        # get the all the column names from the table
        columns = self.history_tree.cget("columns")
        # for  search entry and date entry results
        if self.search_entry.get() and self.lookup_date_dict:
            lookup_record['search'] = self.search_entry.get()
            lookup_record['lookup_date_dict'] = self.lookup_date_dict

        # for only search  entry results
        elif self.search_entry.get() and not self.lookup_date_dict:
            lookup_record['search'] = self.search_entry.get()
            lookup_record['lookup_date_dict'] = None
            
        # for only date entry results
        elif not self.search_entry.get() and self.lookup_date_dict:
            lookup_record['search'] = None
            lookup_record['lookup_date_dict'] = self.lookup_date_dict


         # query for record entered in the entry
        for key_column in columns:
        # query for each key until we dont find empty list
            # when lookuprecord dict values for key is empty
            if not lookup_record["search"] and not lookup_record["lookup_date_dict"]: 
                if len(columns) == 6:
                    # since both are none and we execute this query which 
                    # returns values in ascending order
                    records = query_portfolio_table(user_id=self.user_id,key="user_id",
                                                    value=self.user_id)
                else:
                    records = query_search_transaction(user_id=self.user_id,key="user_id",
                                                        value=self.user_id)
            elif not lookup_record["lookup_date_dict"]: 
                # search for shares details when date entries are empty
                if len(columns) == 6:
                    records = query_portfolio_table(self.user_id, key_column,
                                                    lookup_record['search']) 
                else:
                    records = query_search_transaction(self.user_id,key_column,
                                                        lookup_record['search']) 
            elif not lookup_record['search'] : 
                # search for query related to specific date range
                records = query_search_transaction(self.user_id,key="user_id",
                                                        value=self.user_id,
                                                        start=lookup_record['lookup_date_dict']["!dateentry"],
                                                        end=lookup_record["lookup_date_dict"]['!dateentry2'])

            elif lookup_record['search'] and lookup_record['lookup_date_dict']: 
                # search for share details in specific date range in transaction_history table
                records = query_search_transaction(self.user_id, key_column, lookup_record["search"],
                                                    lookup_record["lookup_date_dict"]["!dateentry"],
                                                    lookup_record["lookup_date_dict"]['!dateentry2'])

            # if we got the results from the query then break from the loop 
            # to avoid duplication/overriding of values from the further iteration
            if records: 
                break


        # clear the treeview
        for recordiid in self.history_tree.get_children():
            self.history_tree.delete(recordiid)

        # destroy the previously opened vacant share label everytime when user searches
        # if label not destroyed here then when user searches for wrong entry and then refreshes the table
        # the vacant label still shows
        self.vacant_shares.destroy()

        if not records:
            # when query could not return the results for user input show the error message on the table
            self.show_vacant_label(title)


        # insert the queried records.
        for index,record in enumerate(records):
            # since we want to always show the latest price and value of shares then we don't need to format the database values here because the daemon thread will already show the formatted latest values
            if "Portfolio" in title and check_market_time():
                # the bool provides a signal to format_values function that user
                #  is searching/refreshing during market open timings
                #  so provide the shrinked list(without current_price and current_values)
                #  because the latest prices will be updated by after callback which
                # gets the current prices and current_values from function in daemon thread
                record = self.format_values(record,title, index, search_on_market_open=True)
            
            # show formatted values for transaction and portfolio 
            # window anytime(market timing open or closed )
            else:
                record = self.format_values(record,title,index)
            row_type = 'evenrow' if index % 2 == 0 else 'oddrow'
            self.history_tree.insert("",'end',values=record,tags=(row_type,))

        # reset variables in order to make paginate_entry function work on search results as well
        self.list_orig_children = [IIDs for IIDs in self.history_tree.get_children()]
        self.max_rows = len(self.list_orig_children)
        self.offset_rows_appeared_from_start = 0
        self.prev_btn['state'] = 'disabled'
        if len(self.list_orig_children) <= self.height_treeview: 
            self.next_btn['state'] = 'disabled'
        else:
            self.next_btn['state'] = 'normal'

        # reset the lookup_record  for next search
        del lookup_record

        # remove the search entry
        self.search_entry.grid_forget()
        # remove the previous entries
        self.search_entry.delete(0, 'end')
        # map again the search table button
        self.search_tbl_btn.grid(row=0, column=0,padx=10, pady=10 )


        # when the search button pressed change the name of the button to "Refresh"
        # this keeps the button text always to refresh 
        # whenever search function is executed in order to refresh the next time
        #  as the text on search_btn is already changing to search 
        # when clicking on the search table or search date button
        self.search_btn.config(text="Refresh")

        if "Portfolio" not in title:
            # map again the search_date button
            self.search_date_btn.grid(row=0, column=1,columnspan=2,padx=10, pady=10 )
            # remove the previous entries
            self.search_date_end.delete(0,'end')
            self.search_date_start.delete(0,'end')

            self.search_date_start.grid_forget()
            self.search_date_end.grid_forget()

            self.search_start_label.grid_forget()
            self.search_end_label.grid_forget()

    def __repr__(self):
        return f" Table_data {self.trans_history_modal}"


# global dictionary that stores the title argument of the partial function in partial_function_lists 
TITLE_DICT = {'qty':None, 'value':None}

def invoke_partial_func(default_option,partial_func):
    """ get the current default option in the option menu to set up the number of shares argument for
        partial function and invoke the partial function, store the title argument of the partial function
        in the dictionary"""


    # invoke the partial function by adding the argument- no_of_shares
    # no_of shares is set as per the default option
    partial_func(no_of_shares=default_option)

    # assign  the title keyword argument of the partial function to the variable
    title_kwarg = partial_func.keywords['title']

    # store the title_kwarg string in the respective key in the dictionary
    # the previous title_kwarg string stored in the key gets overwritten by the new value here too
    # so this way only 2 keys are required to store and pass the 4 title argument values 
    # qty and value keys can store top share by quantiy/value and bottom share by quantity/value
    # which share the similar name in just 2 keys 
    # ex. when user initially select top share by quantity then that title is store in the "qty" key
    # next time user selects bottom share by quantity then previous title is
    #  overwritten by the this new title in the "qty" key
    # the overwriting and storing in key-value pair
    # feature of the dictionary helps to keep the dictionary small and easily understandable
    if "Quantity" in title_kwarg:
        TITLE_DICT['qty'] = title_kwarg
    elif "Value" in title_kwarg:
        TITLE_DICT['value'] = title_kwarg

# class for table showing the portfolio charts
class Table_charts:

    def __init__(self, mster, title,current_price_list_from_thread=[],user_id=1) :

        global clr_var
        clr_var = helpers.clr_var

        self.mster = mster
        self.user_id = user_id
        self.current_price_list_from_thread = current_price_list_from_thread
        
        # create a topLevel window to show the charts window
        self.portf_charts_window = Toplevel(self.mster, bg=clr_var['frm_bg'])
        self.portf_charts_window.geometry("1000x600+50+50")
        self.portf_charts_window.transient(self.mster)
        
        # direct all the events of the application to portfolio charts window
        self.portf_charts_window.grab_set()
        self.portf_charts_window.title(title)

        self.portf_charts_full_frame = Frame(self.portf_charts_window,bg=clr_var['frm_bg'])
        # just using pack() for full frame  makes child frames and widgets in highlt_widget to adjust 
        # and thus causing recalculation even after the widgets are displayed and 
        # we can see the slight movement in the widget in highlt_widget after display, that recalculation is
        # because through pack() window manager thinks that there are other widgets also going to be there in the window
        # and window manager has to keep the space for those potential widgets.
        # using expand=1, fill=both  gives the whole window to to the portf frame
        #  so their is no recalculation after the display of the widget because window manger now knows that 
        #  the frame has taken all the space and no other potential widgets will come along with frame
        # check the test by just using pack(), and the below case you will notice no
        #  movement in the widget using the below case
        self.portf_charts_full_frame.pack( expand=1,fill="both")

        self.create_highlt_and_chart()
        self.portf_charts_window.protocol("WM_DELETE_WINDOW", self.portf_charts_window.destroy)
        

    def create_highlt_and_chart(self):
        # list for the share_num_option optionmenu to select the shares 
        select_share_list = [1,2,3,4,5]
        self.default_option = select_share_list[-1]
        style_widget = ttk.Style()
        style_widget.configure("TMenubutton",background=clr_var['wgt_bg'],
                                font=clr_var['fontS10'],  foreground=clr_var['btn_font_fg'],
                                cursor="hand2")

        # for newly registered user who has not bought any shares or 
        # the user who has sold all his shares which makes self.current_price_list_from_thread empty []
        # so assign random variables to the self.current_price list 
        # so that below functions work and since we are making the chart invisible anyway 
        # it doesn't matter what the chart shows
        
        with closing(connect("model.db")) as conn, conn:

            query = f"SELECT company_symbol,company_name,share_owned FROM \
                        portfolio_records WHERE user_id = {self.user_id} "
            data_frame0 = pd.read_sql(query,conn)
            # sort the data_frame in descending order by share_owned to show 
            # descending order values by default in the chart
            # sorting data_frame will help to display chart from type_of_chart option menu 
        
        # when the user has newly registered the querying to portfolio records will return empty list
        #  which will make dataframe empty because user has not bought any shares or sold all his shares
        if data_frame0.empty:
            data_frame_dict = {"id":0,"company_symbol":"NA","company_name":"NOT APPLICABLE","share_owned":1}
            data_frame0 = pd.DataFrame([data_frame_dict])

            self.current_price_list_from_thread = [(0, 1, 1)]

        # when the user has just logged in then self.current_price_list_from_thread will be empty
        #  initially which gets updated by threaded function
        # so use the values from database to update self.current_price list
        #  in order to show charts based on previous days value
        elif not self.current_price_list_from_thread :
            data_frame0.sort_values(by="share_owned", inplace=True, ascending=False)
            portf_history = query_portfolio_all(user_id=self.user_id)
            for values in portf_history:
                self.current_price_list_from_thread.append((values[0], values[-2], values[-1]))

        # when user opens the charts in between browsing the app
        elif self.current_price_list_from_thread:
            data_frame0.sort_values(by="share_owned", inplace=True, ascending=False)

        index,current_price, current_value = zip(*self.current_price_list_from_thread)

        # adding current_price and current_value column and values to dataframe
        data_frame = data_frame0.assign(current_price=current_price,current_value=current_value)

    
        #  .max gives the single max value ex. 4
        # isin searches in the dataframe for max value(passed as a list ex. [4], by default searches in dataframe ) 
        # and gives the boolean  ndarray/dataframe object in same shape as original dataframe for all matches
        # .any returns 1d array/pandas series object of bools for any match and not all matches
        # putting pandas series/1d array from .any in dataframe returns 
        # dataframe object of the actual share value details that matched
        # .iloc then returns the 0th row from the dataframe as 1d array/pandas series object
        # all the below variable are data_frame series objects and need to be indexed by key/column
        #  to the get the particular value from the data frame ex most_valuable_share['current_value'] 
        most_valuable_share =data_frame[(data_frame.isin([data_frame['current_value'].max()])).any(axis=1)].iloc[0]
        most_valuable_share_value = dollar_format(most_valuable_share['current_value'])
        least_valuable_share =data_frame[(data_frame.isin([data_frame['current_value'].min()])).any(axis=1)].iloc[0]
        least_valuable_share_value = dollar_format(least_valuable_share['current_value'])
        most_bought_share =  data_frame[(data_frame.isin([data_frame['share_owned'].max()])).any(axis=1)].iloc[0]
        least_bought_share = data_frame[(data_frame.isin([data_frame['share_owned'].min()])).any(axis=1)].iloc[0]


        label_frame = Frame(self.portf_charts_full_frame, bg=clr_var['frm_bg'],width=770,height=100)
        label_frame.pack()

        def highlt_widget(frame,text1=None,text2=None,text3=None,imagefile=None, color=None):
            highlight_frame = Frame(frame,  bg=clr_var['wgt_bg'],
                                    highlightbackground=clr_var['frm_bg'],highlightthickness=3,)
            # changing from grid to pack makes the widget appear in their natural position
            # so tkinter doesn't have to do calculations to adjust the position of the frame widgets
            # which makes sure  empty screen doesn't show up showing label-frames background color on text loading
            # although the text in the text widget still appear late due to insert function being O(N)
            # but the transition of text function has become smoother because of frame's background
            # color matching that of text widget on loading/mapping the widget on screen when chart window is opened
            highlight_frame.pack(side="left",padx=(0,10),pady=(10,0))

            config_change(highlight_frame, highlightbackground1=clr_var['wgt_bg'],highlightbackground=clr_var['frm_bg'])

            title_label = Label(highlight_frame, text=text1,
                                font=clr_var['fontM8b'], fg=clr_var['btn_font_fg'],
                                background=clr_var['wgt_bg'],anchor="w",width=17)
            title_label.grid(row=0,columnspan=2,column=0,pady=5, padx=10, sticky="w")

            icon_image = Label(highlight_frame,bd=0,bg=clr_var['wgt_bg'])
            icon_image.grid(row=1,rowspan=2,column=0,sticky="w",padx=(10,0), pady=(0,10))
            image_widget(icon_image,imagefile,(40,35))

            # for newly registered user that hasn't bought any shares set text to 0
            if len(data_frame) == 1 and data_frame.loc[0,"company_symbol"] =="NA" :
                if "Valuable" in text1:
                    text2 = "$0.00"
                else:
                    text2 = 0

            value_label = Text(highlight_frame,width=13,height=1,
                                font=clr_var['fontS11b'],bg=clr_var['wgt_bg'],
                                bd=0,pady=2,cursor="arrow", 
                                selectbackground=clr_var['wgt_bg'])
            value_label.grid(row=1,column=1,rowspan=2, padx=(10,10),pady=(0,10),sticky="w")

            value_label.tag_configure("big",font=clr_var['fontS14'],foreground=clr_var['btn_bg'],)

            value_label.insert("1.0",text2, "big")

            # to prevent default selection of the whole frame when left clicked on the text
            def handle_double_click(event):
                return "break"

            value_label.bind("<Button-1>", handle_double_click)

            value_label['height'] = 2
            value_label.tag_configure("small",font=clr_var['fontS8b'],
                                      foreground=clr_var['btn_font_fg'],offset=4)
            value_label.insert("end","\n"+text3,"small")
            value_label.config(state='disabled')

            return 


        highlt_widget(label_frame,"Most Valuable share",most_valuable_share_value,
                          f"{most_valuable_share['company_name']}",
                          imagefile="images/trend_up.png")
        highlt_widget(label_frame,"Least Valuable share",least_valuable_share_value,
                          f"{least_valuable_share['company_name']}",
                          imagefile="images/trend_down.png")

        highlt_widget(label_frame,"Most qty share",f"{most_bought_share['share_owned']}",
                            f"{most_bought_share['company_name']}",
                            imagefile="images/trending.png")

        highlt_widget(label_frame,"Least qty share",f"{least_bought_share['share_owned']}",
                            f"{least_bought_share['company_name']}",
                            imagefile="images/recession.png")

        # background frame to place all the charts
        self.frame_chart = Frame(self.portf_charts_full_frame,bg=clr_var['frm_bg'],width=930, height=480 )

        self.frame_chart.pack(pady=(10,0)) 
        self.frame_chart.grid_propagate(0)


        def data_for_chart( data_frame,sort, select_type,title=None,  asc=False,no_of_shares=3):
            """ prepares the data for the chart selected through type_of_chart option menu"""
            # sort the data_frame in descending order by share_owned to show 
            # descending order values by default in the chart
            # sorting data_frame will help to display chart from type_of_chart option menu 
            # sort based on sort key argument from the function and sort in descending order
            data_frame.sort_values(by=sort,inplace=True, ascending=False)

            #REST value is the value calculated to show the rest of shares value and quantity
            # ex if selected option in top or bottom no of shares with REST value  is 3 means
            # 3 will be the no of actual shares that will be displayed and 4th value will be REST value
            # which the sum of quantity or share value of all the shares that are not shown on the chart
            # so it gives relation of the contribution of the 3 shares w.r.t rest of the shares also
            if select_type == "head":
                if len(data_frame.index) - no_of_shares > 0:
                    # no of shares is the value that is added as argument to the partial function when partial
                    # function is invoked on selection of the option from the option menu
                    # tail gives the value from the end of the data_frame

                    REST_share_owned = data_frame['share_owned'].tail(
                                        len(data_frame.index) - no_of_shares).sum()
                    REST_share_value = round_format(data_frame['current_value'].tail(
                                                     len(data_frame.index) - no_of_shares).sum())
                    REST_data_frame = pd.DataFrame({"company_symbol":["REST"],"company_name":["REST"],
                                                    "share_owned":[REST_share_owned],"current_price":[0],
                                                    "current_value":[REST_share_value]})

                    # head gives the value from the start of the dataframe
                    # copy the values to assign to the variable to avoid chained indexing problem
                    # and also data_frame is sorted below
                    # so it is better to a use a copy to change copy data_frame values
                    data_frame = data_frame.head(no_of_shares).copy(deep=True)
                    # sort the data_frame on the basis of the type of chart option selected by the option menu
                    # since type of chart selected in the option menu is top share 
                    # asdending is False meanign sort in descending order
                    data_frame.sort_values(by=sort,inplace=True, ascending=asc)
                    # concatenate the REST data_frame to the original data_frame
                    data_frame = pd.concat([data_frame,REST_data_frame], ignore_index=True)
                else:
                    # when all shares options is selected in the option menu show just the shares
                    data_frame = data_frame.head(no_of_shares).copy()

            elif select_type == "tail":
                if len(data_frame.index) - no_of_shares > 0:
                    REST_share_owned = data_frame['share_owned'].head(len(data_frame.index) - no_of_shares).sum()
                    REST_share_value = round_format(data_frame['current_value'].head(len(data_frame.index) - no_of_shares).sum())
                    REST_data_frame = pd.DataFrame({"company_symbol":["REST"],"company_name":["REST"],
                                                    "share_owned":[REST_share_owned],"current_price":["NA"],
                                                    "current_value":[REST_share_value]})
                    
                    data_frame = data_frame.tail(no_of_shares).copy()

                    # sort the data_frame on the basis of the type of chart option selected by the option menu
                    # since type of chart selected in the option menu is bottom share 
                    # asdending is True meanign sort in ascending order
                    data_frame.sort_values(by=sort,inplace=True, ascending=asc)

                    data_frame = pd.concat([data_frame,REST_data_frame], ignore_index=True)
                else:
                    data_frame=data_frame.tail(no_of_shares).copy()
                    
                    # sort the data_frame on the basis of the type of chart option selected by the option menu
                    # since type of chart selected in the option menu is all share 
                    # asdending is False meanign sort in descending order, 
                    # because best share share should appear at the top of the chart
                    data_frame.sort_values(by=sort,inplace=True, ascending=asc)
            # draw chart on the basis of the type_of_chart option selected from the option_menu
            draw_chart(self.frame_chart,data_frame,title=title)

        def draw_chart(frame, data_frame, title=None):

            fig1 = Figure(figsize=(4.5,2.5), dpi=100, facecolor=clr_var['wgt_bg'])
            # tight_layout adjust the padding and spacing of axes object in figure to fit the all the 
            # labels,legends, ticks,spinesetc all the graph elements in axes object
            # properly in the figure        
            fig1.tight_layout()

            # use add_axes instead of add_subplot for axes1 so that pie chart
            #  appears at the same position always
            # for all the different values of the shares, in axes using subplot
            #  the pie chart position changes
            # when the share values in the pie chart changes
            axes1 = fig1.add_axes([0.1,0,1,1])

            fig2 = Figure(figsize=(4.5,2.5),dpi=100, facecolor=clr_var['wgt_bg'])
            fig2.tight_layout()
            axes2 = fig2.add_axes([0.1,0,1,1])

            #  constrained layout works the same as tight_layout
            fig3 = Figure(figsize=(4.5,2.5),constrained_layout=1,dpi=100, facecolor=clr_var['wgt_bg'])
            axes3 = fig3.add_subplot(1,1,1)

            fig4 = Figure(figsize=(4.5,2.5),constrained_layout=1,dpi=100,facecolor=clr_var['wgt_bg'])
            axes4 = fig4.add_subplot(1,1,1)

            def pie_chart(axes,show_by):
                # sorted dataframe in descending order to match the order orientation with barh chart
                data_frame_pie = data_frame
                # mathsf tex command in string is used to show the text in sans-serif small font size than normal text
                # this way the percentage can appear below legend in smaller size in sans-serif font
                label_percent = [f'{label}\n' + rf'$^\mathsf{{{(values*100/sum(data_frame_pie[show_by])):.2f}\%}}$' 
                                 for label,values in zip(data_frame_pie["company_symbol"],data_frame_pie[show_by])]
                
                # pie chart returns the list of patches which are unpacked  here
                patch_label, _ = axes.pie(data_frame_pie[show_by],labels=data_frame_pie['company_symbol'],
                                          frame=0,shadow=True,startangle=90, labeldistance=None)
                # this makes the pie chart uniformly circular on all sides
                # by adjusting the padding and spacing on the side of the pie chart
                axes.set_aspect('equal')
         
                def make_legend_handle(patches_label):
                    """ creates custome legend handle patch for pie chart legend
                        using matplotlib Path 
                        the algorithm is modified based on the example from documentation
                        https://matplotlib.org/stable/gallery/lines_bars_and_markers/marker_reference.html#markers-created-from-paths

                        """
                    set_handle = []
                    # the loop creates the legend handle for all the company symbol
                    for ind,sym in enumerate(data_frame_pie["company_symbol"]):
                        # creating custom legend marker using matplotlib Path for pie charts
                        circle1 = Path.circle(radius=0.5)
                        circle = Path.circle(radius=1.5) 
                        # vertices and codes are returned from the helper function .circle()
                        donut_circle = Path(
                            vertices=np.concatenate([circle1.vertices, circle.vertices[::-1, ...]]),
                            codes=np.concatenate([ circle1.codes, circle.codes ]))
                        # making Line2D artist using the donut_circle marker path 
                        # to create legend handle patches for legend
                        # custom legend handle patch color is set as per the patches face_color
                        mark1 = Line2D([0],[0], marker=donut_circle,fillstyle='full',
                                         color=patches_label[ind].get_facecolor(), 
                                         markersize=15,linestyle="")
                        # store the legend handle patch in the set_handle list
                        set_handle.append(mark1)
                    return set_handle
                
                # make the custom legend on the basis of the custom handle created by make_legend_handle function    
                axes.legend(handles=[*make_legend_handle(patch_label)],
                                    labels=label_percent,bbox_to_anchor=(-0.1,0.5),
                                    loc="center right",fontsize=9, 
                                    labelcolor=clr_var['btn_font_fg'])

                # center circle to make pie chart appear as donut chart
                centre_circle_donut = plt.Circle((0, 0), 0.70, fc=clr_var['wgt_bg'])
                # add the center circle to pie chart
                axes.add_artist(centre_circle_donut)
                return patch_label, label_percent

            # donut pie chart
            patch_pie, percent  = pie_chart(axes1, "share_owned")
            patch_pie1 ,percent1 = pie_chart(axes2,"current_value")
            # horizontal bar chart
            bar1=axes3.barh(data_frame["company_symbol"],data_frame['share_owned'] )
            bar2=axes4.barh(data_frame["company_symbol"],data_frame['current_value'] )
            
            # remove the bar graph frame from bar chart
            axes3.set_frame_on(0)
            axes4.set_frame_on(0)

            # color the ticks/labels text as per the font theme of the app
            axes3.tick_params(axis='x', colors=clr_var['btn_font_fg'])
            axes4.tick_params(axis='x', colors=clr_var['btn_font_fg'])
            axes3.tick_params(axis='y', colors=clr_var['btn_font_fg'])
            axes4.tick_params(axis='y', colors=clr_var['btn_font_fg'])

            # color the grid inside the bar graph as per background color
            axes3.grid(color=clr_var['wgt_bg'])
            axes4.grid(color=clr_var['wgt_bg'])
            
            # invert axis to show the first share  and so on from the top of the bar graph
            # instead from bottom of the bar graph which is default for horizontal bar graph
            axes3.invert_yaxis()
            axes3.invert_xaxis()
            axes4.invert_yaxis()
            axes4.invert_xaxis()
            
            # set x axis max limit for the bar graph to size the width of the bar graphs accordingly
            axes3.set_xlim(0,most_bought_share["share_owned"]+5)
            axes4.set_xlim(0, most_valuable_share["current_value"]+300)
            
            # xaxis will now show integers instead of float
            axes3.xaxis.get_major_locator().set_params(integer=True) 
            axes4.xaxis.get_major_locator().set_params(integer=True)

            def make_tooltip(axes,patch_list,fig,percent=None):
                """ tooltip algorithm primary implementation(with some modification based on charts needs)
                    is based on this post  
                    
                    https://stackoverflow.com/questions/50560525/
                    how-to-annotate-the-values-of-x-and-y-while-hovering-mouse-over-the-bar-graph
                    
                """
                annot = axes.annotate("", xy=(0,0), xytext=(15,-22),textcoords="offset points",
                                    bbox=dict(boxstyle="round, pad=0.6", fc=(1.0, 0.7, 0.7), ec="none", ),
                                    arrowprops=dict(arrowstyle="wedge,tail_width=0.6", relpos=(0.5,1.3),
                                    fc=(1.0, 0.7, 0.7),ec="none", alpha=1, connectionstyle="arc3,rad=-0.95" ))

                # set annotation to invisible by default                
                annot.set_visible(False)

                if percent and patch_list.__class__.__name__ == 'list':
                    # store the patches and their label_percent as tuple item in the patch_list
                    patch_list =[(patch,percnt) for patch,percnt in  zip(patch_list,percent)]
                else:
                    # patch_list for bar1/bar2 is container object for artist of barh graph patches
                    # store the artist patches from the container object into list
                    # enumerate index is just a filler value not used for barh patches in the functions below
                    patch_list = [(patch,ind) for ind,patch in enumerate(patch_list.patches)]
                    
                def update_annot(patch, percent):
                    # check percent type is not int
                    if percent.__class__.__name__ != 'int':
                        # calculate x,y values for annotation to appear on the axes for the chart
                        ang = (patch.theta2 - patch.theta1)/2 + patch.theta1
                        y = np.sin(np.deg2rad(ang))
                        x = np.cos(np.deg2rad(ang))
                        # for the pie chart values at the bottom of the chart
                        # which partially/fully hides the annotation labels for the real y value
                        if y < -0.90:
                            y = -0.65
                        # show the label_percent as annotation label text for annotation
                        annot_label = percent
                        text = f"{annot_label}"
                        # set annotation x,y value
                        annot.xy = (x,y)  
                    #percent is not used here at all because it is just a filler value for function
                    # to accomodate percent value for pie chart
                    else:
                        
                        # here get_x and get_y are 0 so x and y values reflect the original value of the share data which is width
                        y = patch.get_y()+patch.get_height()/2.
                        # when x value goes beyond max limit value set x value to be max limit value
                        x = patch.get_x()+patch.get_width() if patch.get_width() < axes.get_xlim()[1] \
                                                            else axes.get_xlim()[1]
                        # set annotation x and y coordinates
                        annot.xy = (x,y)                    
                        # use enumerate to loop because indexes are rearranged due to sorting before 
                        # and row no has to match with y axis using data_frame['company_name'][data_indx]
                        for indx,data_indx in enumerate(data_frame.index):

                            if y == indx:
                                # quantity(x)xaxis value is numpy.int32 type while symbol(y)yaxis value is numpy.float64
                                # value(x)xaxis value is numpy.float64 same as symbol(y)yaxis value numpy.float64,
                                # so use that in condition and change the format of x to display on tooltip
                                # this condition only format the value and not the quantity 
                                # quantity is directly passed to the text variable below
                                if type(y) == type(x) :
                                    # check if x values is equal to the xlim value
                                    # if x value is equal to xlim that means original x value ie width value is higher
                                    # than the xlim so get the value to display
                                    # axes.get_xlim()[1] is numpy.float64 thats why its shows formated value in qty for rest
                                    if x == axes.get_xlim()[1]: 
                                        x = patch.get_width()
                                        if x > 100:
                                            x = dollar_format(x) 
                                        else: # for not formatting the rest value in quantity
                                            x = x

                                    # else show the original x value
                                    else:
                                        x = dollar_format(x) 
                                # text shows formatted value of value and unformatted value for quantity
                                text = f"{x}\n{data_frame['company_name'][data_indx]}" 
                        
                    # set the annotation text and make annotation opaque by raising alpha value to 1
                    annot.set_text(text)
                    annot.get_bbox_patch().set_alpha(1)
                    return

                def hover(event):
                    # make the annotation visible on hover
                    vis = annot.get_visible()
                    # check if mouse is hovering inside the axes of the bar graph
                    if event.inaxes == axes:
                        # when mouse hovers the section/patch of the bar graph/pie chart show the tooltip
                        for patch,percnt in patch_list:
                            cont, ind = patch.contains(event)
                            if cont:
                                # get the x y coordinates and set the text to show the annotation
                                update_annot(patch,percnt)
                                annot.set_visible(True)
                                # redraw the figure to show the annotation tooltip
                                fig.canvas.draw_idle()
                                # flush events makes the annotation appear instantly
                                fig.canvas.flush_events()
                                return


                    if vis:
                        # when mouse hovers away from the bar graph and axes make the tooltip disappear
                        annot.set_visible(False)
                        
                        fig.canvas.draw_idle()
                        fig.canvas.flush_events()
                    return

                # set the binding on fig.canvas to check mouse hover and invoke callback
                fig.canvas.mpl_connect("motion_notify_event", hover)
                
                def disappear(event):
                    # as mouse hovers out of the figure quickly the annotation stays visible on the figure
                    # so in order to make that annotation disappear  set the event handler below
                    # after setting visibility to false  redraw the figure to reflect/show the changes 

                    annot.set_visible(False)
                    fig.canvas.draw_idle()
                    fig.canvas.flush_events()
                    return

                # figure_leave_event invokes the disappear callback
                fig.canvas.mpl_connect("figure_leave_event", disappear)
            
            make_tooltip(axes1,patch_pie,fig1, percent=percent)
            make_tooltip(axes2,patch_pie1,fig2, percent=percent1)
            make_tooltip(axes3,bar1,fig3)
            make_tooltip(axes4,bar2,fig4)

            def make_chart_widget(fig,axes,row,col,title=title,  text=None):
                """ makes the matplotlib chart as tk widget to show on the chart window"""
                # find the existing same chart widget  with existing values               
                destroy_widget = frame.grid_slaves(row,col)
                if destroy_widget:
                    # destroy existing same chart with existing values to  create new same chart
                    # with different newer values and also to prevent 
                    # memory leak because both previous and current newly created same chart will be there 
                    # in frame.grid_slaves() which consumes unnecessary memory
                    destroy_widget[0].destroy()
                
                # frame for charts
                chart = Frame(frame,bg=clr_var['wgt_bg'], width=450,height=230)
                chart.grid(row=row,column=col,padx=(0,15),sticky="w")
                chart.pack_propagate(0)

                def reset_all_shares_without_REST_value(default_no):
                    """when selected_option in option menu then show all the shares without
                    calculating the REST value and just showing shares data for selected shares or all shares"""

                    # the default no of share as per either the share no at the opening of the chart window
                    # or the default no will be based on the current default no
                    # ex during opening of the chart the default no is 4 so 4 shares will show
                    # when user then selects option 2 in option menu(for top shares or bottom shares or all shares)
                    #  the  current default value will become 2, so when user selects the all shares option
                    # the chart will directly show 2 shares because that is current default value
                    #  instead of 4 shares which was default value at the start
                    self.default_option = default_no
                    if fig == fig1:
                        title_label = "Quantity"
                        #Mutable objects like lists, sets, dicts are passed by reference 
                        # so don't need to mention global TITLE dict
                        #immutable objects like int, str and tuple are passed by value
                        #  so in order to use them in different functions use global
                        TITLE_DICT["qty"] = None
                    elif fig == fig2:
                        title_label = "Value"
                        TITLE_DICT["value"] = None
                    # draw the charts for all shares based on the default option
                    draw_chart(self.frame_chart,self.data_frame1.head(self.default_option),title_label)
                    return

                if fig == fig1 or fig == fig2:
                    frame_title = Frame(chart,name="frame title" ,bg=clr_var['wgt_bg'], width=450, height=25)
                    #  using pack_propagate and using side orientation 
                    #   in the widgets(label,option_menu) in frame_title
                    #  inside this frame makes those widget appear at the natural position so every time
                    #  they appear/visible on the screen so their less calculation involved 
                    #  in their position so they become visible super fast and almost 
                    #  immediately when changing the option_menu
                    frame_title.pack()
                    frame_title.pack_propagate(0)

                    lbltext = "Contribution by Quantity" if text=="figure1" else "Contribution by Value"
                    label = Label(frame_title, name="label", text=lbltext, bg=clr_var['wgt_bg'],
                                    font=clr_var['fontS11b'],fg=clr_var['ttl_fg'])
                    label.pack(side="left")
                    
                    select_option = ["Shares", "Top no of shares v/s rest", "Bottom no of shares v/s rest"]

                    if title:
                        if "Bottom" in title:
                            default_label = select_option[2]
                        elif "Top" in title:
                            default_label = select_option[1]
                        else:
                            default_label = select_option[0]
                    else:
                        default_label = select_option[0]

                    def show_chart(selected_option):
                        """ show the chart based on the type_of_chart option"""
                        if fig == fig1:
                            if selected_option == "Top no of shares v/s rest":
                                # get the default value from the start or the set default value
                                # from invoke function
                                invoke_partial_func(self.default_option,self.partial_func_lists[2])
                            elif selected_option == "Bottom no of shares v/s rest":
                                invoke_partial_func(self.default_option,self.partial_func_lists[3])
                            else:
                                # when selected_option is all shares without rest value
                                reset_all_shares_without_REST_value(self.default_option)

                        elif fig == fig2:

                            if selected_option == "Top no of shares v/s rest":
                                invoke_partial_func(self.default_option,self.partial_func_lists[0])

                            elif selected_option == "Bottom no of shares v/s rest":
                                invoke_partial_func(self.default_option,self.partial_func_lists[1])
                            else:
                                # when selected_option is all shares without rest value
                                reset_all_shares_without_REST_value(self.default_option)
                        return

                    def set_default_invoke_partial_func(selected_option):
                        """ sets the default_option as per the selected button value,
                            invokes partial_function for top and bottom shares
                            or reset function for all shares"""
                        
                        for share_no in select_share_list:
                            # check share_no matches the seleced option value
                            if share_no == selected_option:

                                partial_func_lists_copy = self.partial_func_lists
                                for  partial_funcs in partial_func_lists_copy:
                                    title_kwarg = partial_funcs.keywords['title']

                                    if fig == fig1 and title_kwarg == TITLE_DICT["qty"]:

                                        # setting the default label for share_num_option optionmenu 
                                        # to show when the option menu reloads
                                        self.default_option = share_no
                                        # invoke/call the partial function
                                        partial_funcs(no_of_shares=share_no)
                                        # when the title_kwarg found then return from the function completely                                        
                                        return
                                    elif fig == fig2 and title_kwarg == TITLE_DICT["value"]:

                                        # setting the default label for share_num_option optionmenu to 
                                        # show when the option menu reloads
                                        self.default_option = share_no
                                        # invoke/call the partial function
                                        partial_funcs(no_of_shares=share_no)
                                        return
                                    
                                # when selected_option is all shares
                                # this function is executed when title_kwarg is not found above
                                reset_all_shares_without_REST_value(selected_option)
                                return

                    # option menu on top of the charts to select the charts based on the selected option
                    share_num_option = option_menu(style_widget,frame_title,self.default_option,
                                                    select_share_list, func=set_default_invoke_partial_func)
                    share_num_option.pack(side="right")

                    type_of_chart = option_menu(style_widget,frame_title,default_label,
                                                select_option,func=show_chart)
                    type_of_chart.pack(side="right")

                plot_frame = Frame(chart,name="chart",bg=clr_var['wgt_bg'])
                plot_frame.pack()
                plot1 = FigureCanvasTkAgg(fig,plot_frame)
                plot1.draw()
                plot_wgt = plot1.get_tk_widget()
                plot_wgt['background'] = clr_var['wgt_bg']
                # if  pady is not added on both the sides it shows a white thin line at the bottom 
                # of fig1,fig2 frames
                plot_wgt.pack(padx=5, pady=5)                

                # for newly registered user that hasn't bought any share
                #  set hide the visibility of the figure and instead show the below message
                # can't use .loc because it search for literal label "0"
                #  to search for values at index 0 when len(data_frame) is 1 
                # use .iloc[0,1] 0->row number, 1-> col number
                if len(data_frame) == 1 and data_frame.iloc[0,1] =="NA":

                    # fig.set_visible(False)
                    axes.set_visible(False)
                    # when user doesn't have shares in his portfolio show the label instead of the chart
                    vacant_shares = Label(chart,text="You don't have any shares in the portfolio to show analysis",font=clr_var['fontS11'],
                                          wraplength=300,justify="center",
                                          bg=clr_var['wgt_bg'], fg=clr_var['ttl_fg'])
                    vacant_shares.place(relx=0.18,rely=0.5)

               
            if title:
                if "Quantity" in title :
                    # when user selects the option in contribution by quantity section show the quantity charts
                    make_chart_widget(fig1,axes1,1,0,title,text="figure1")
                    make_chart_widget(fig3,axes3,2,0,title, )

                    return

                if  "Value" in title:
                    # when user selects the option in contributino by  value section show the value charts
                    make_chart_widget(fig2,axes2,1,1,text="figure2")
                    make_chart_widget(fig4,axes4,2,1)
                    return

            # https://www.tcl.tk/man/tcl8.4/TkCmd/grid.html#M26
            # line 1845 tkinter __init__.py def grid slaves docstrings where grid_slaves return list of slaves in their packing order
            """ most recent widget appear on top of the stacking order that 
            means that are packed first that is why i have arrange made the widgets 
            pack in descending order because the option menu and label takes less time 
            to pack/visible using this descending order instead of ascending order used above"""
            make_chart_widget(fig4,axes4,2,1,title)
            make_chart_widget(fig3,axes3,2,0,title)
            make_chart_widget(fig2,axes2,1,1,title, text="figure2")
            make_chart_widget(fig1,axes1,1,0,title,text="figure1")


        # partial function creates charts when invoked in set_default_invoke_partial_func
        # the arguments to create charts for partial function is stored in the list
        # these arguments are group together by the functools.partial function along the chart_highlt function
        argument_for_partial_func_list = [("current_value","head","Top Shares by Value", False),
                                ("current_value","tail","Bottom Shares by Value", True),
                                ("share_owned","head","Top Shares by Quantity", False),
                                ("share_owned","tail","Bottom Shares by Quantity", True)]
        # partial func list keeps track of the partial functions 
        # because when user selects the option from the option menu
        # the functions in the list are invoked in set_default_invoke_partial_func function
        self.partial_func_lists = []

        for arg in argument_for_partial_func_list:
            # the function to invoke from the button when user the selects the option from option menu
            chart_func = partial(data_for_chart,data_frame,
                                sort=arg[0],select_type=arg[1],
                                title=arg[2],asc=arg[3])
            # creating a button just for the chart_func above and not packing the button but invoking chart_func
            # function using the plot_chart_button.invoke() in the invoke_funct function
            # append the button to chart_button_list in order to then use the list in invoke_funct above 
            # to get the button to invoke the function from the buttons in the list 
            self.partial_func_lists.append((chart_func))


        # create a deep copy of the data_frame which copies all the dataframe data to the new variable
        # creating a deep copy is necessary in order to sort the values in the draw chart function which
        # changes the dataframe passed inside the draw_chart functions to make the charts
        # creating a deep copy keeps the original dataframe intact and original dataframe values are used 
        # in the partial function above which gets invoked in the option_menu
        self.data_frame1 = data_frame.copy(deep=True)

        draw_chart(self.frame_chart,self.data_frame1)
        
    def __repr__(self) :
        return f"Table_charts {self.portf_charts_window}"
