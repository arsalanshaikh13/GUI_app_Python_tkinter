import os
import dotenv
import re
import requests
import shutil
import threading
import concurrent.futures
import time
import webbrowser
import helpers 


from tkinter import (Entry, ttk,  Label, Button, Frame, 
                    messagebox,  filedialog, Text)
from helpers import ( Transaction, Portfolio, clr_var,clr_var_dark, clr_var_light,config_change ,
                    image_widget, check_market_time, dollar_format, round_format, make_button_dark)
from models import  (query_latest_transaction, query_cash,
                    query_portfolio, query_portfolio_all,query_invested_value, 
                    query_user,update_user, update_portfolio_latest, Transaction_db)
from window import Transaction_modal, Table_data,Table_charts, ToolTip, lookup_latest
from functools import partial
from sqlite3 import InterfaceError, OperationalError, IntegrityError, Warning



def confirmation_message(value, message):
    """ show the dialog box asking for confirmation message on transaction"""
    response = messagebox.askokcancel("Confirm Transaction", f"Do you want to {message} {value}?")
    return response


class Dashboard_window:

    def __init__(self, mster, session_dict, mode,  login_class) :
        # reflect the default color changes when user logs in the next time after changing the color mode in previous session
        # color variables is based on the default mode of the app 
        # which is either by default at the start of the app or when user changes the color mode in the app
        global clr_var
        clr_var = helpers.clr_var
        
        # root master variable
        self.mster = mster
        self.mode = mode
        # login_form class passed into dashboard from login_form in order to use it to create/load the login window on logout        
        self.login_class= login_class

        # full cover the root window with dashboard frame
        self.dashboard_frame = Frame(self.mster ,bg=clr_var['frm_bg']) 
        self.dashboard_frame.pack(fill="both", expand=1)

        # dashboard session dictionary storing the values passed on login
        self.session_dash = session_dict

        # variables that will be used to pass on between tkinter thread and daemon thread
        # daemon thread function that will continously request current market price from iexcloud api 
        # this list will store the current price for each share 
        # this list will then pass between portfolio table window,charts window in tkinter thread
        self.current_price_list_from_thread = []

        # this list will have the current prices and details of shares which will be used to update the database 
        # when user exits the app through quitting or logging out
        self.update_price_list_on_exit = []
        
        # on changing the color mode of the app new daemon thread is started because dashboard window is created/reloaded again
        # since we don't want threadpool executor from previous daemon to throw attribute error for not declaring transaction_not_done
        # on changing the color mode of the app 
        # set it to false so that threadpoolexecutor reutrns from the function in the previous thread
        #  and stop the previous daemon thread on logout and quit
        self.transaction_not_done  = False
        # variable to track the flash_messages after id
        self.flash_after_id = None
        self.Header_frame()

        self.Main_frame()

        self.Footer_frame()
        # exit handler callback 
        self.mster.protocol("WM_DELETE_WINDOW", self.quit_me_dash)

    def quit_me_dash(self):
        """asks for the confirmation before quitting, update the user's current portfolio value, 
        update share price of each share in the portfolio, sends the signal to stop the threads, 
        waits for the threads to finish, clears the session and then closes the app """

        # only update the current_value column in the database if the user spends considerable time on the app
        # if the user accidentally closes the app then the update function won't take place

        # we have overwritten the root.protocol above so this function performs even when we logout so do the following
        # only perform this operation when user closes the window without logging out
        # if the user has logged out then just close the window
        # when user exits from app self.session_dash will have details of user so this condition will be true  so ask for permission to exit
        # when user has logged out and then closes window then self.session_dash will be empty so condition will be false so don't ask for confirmation after logging out 
        # checking for threadpool_executor attribute and not bool threadpool_execution gives us time to let the threads run for some time 
        # when user chooses the confirmation message then python will check 
        # for thread_executoin bool in the meantime the threads themselves would have completed their IO 
        # and will probably in sleep mode ,by the time bool threadpool_execution is 
        # checked and start_thread is joined and threadpool_executor threads would have finished their function 
        # so we can quit the program faster
        # Internet_on will be set to false during the connectoin error inside threadpool functions 
        # so confirmation message won't be asked when internet connection is off
        # otherwise internet bool will be true all the time and even
        # when internet connection is switched on and off during app session, 
        # the threads only will start when either color mode is changed or user logs out and then logs in because both of the function requires Dashboard window class to be reset again
        # and confirmation message will be asked only on the basis of threadpool_execution attribute which is set only when there are threads running 
        
        # self.session_dash makes sure the user session is on,
        # threadpool execution makes sure that the threadpool executor threads are working which market is open and there are changes in the portfolio value of user
        # internet on makes sure internet connection is on 
        if self.session_dash and hasattr(self, "threadpool_execution") and self.Internet_ON:
            # make sure to remind the user that he is consciously exiting the app  without signing out
            # as user might have clicked on closed window accidently
            # the confirmation dialog box will only appear during the browsing session in the 
            # dashboard_window of the app and not in login or registration window
            # if user has logged out the self.stop thread would be true so this condition won't be met 
            # so after logging out app won't ask for confirmation message
            # when user has logged out the self.session_dash would have been cleared and 
            # empty so the above condition won't be true so on logging out
            #  dialog box won't appear at all and also so no further updation of database below

            response = confirmation_message("without signing out", "Exit")
            if not response:
                return False
            
            # only join threads when self.Start_threads is actually referring/assign to a thread and not to None, 
            # start_thread will refer to none when threads are stopped either user 
            # has sold all his shares or has logged out
            if  self.threadpool_execution and self.Start_thread:
                #set the stop_thread bool to true to send the signal to functions running in daemon threads
                # to return from their functions because user is quitting the app 
                self.stop_thread  = True

                # as threadpool threads and are joined together so they finish only when
                # all the threads in threadpool executor are finished 
                # which makes daemon thread running as well until threadpool threads are running
                # wait for the threadpool threads to finish by making the main tkinter thread wait because of join() 
                # to make sures that all the threads are finished execution before exiting
                # use join just before destroying the thread so that join gets activated only on exit function and not obstruct any other operation of the app
                # the app will only wait for the time for threadpool executor threads to exit/return from their tasks and not the sleep time
                self.Start_thread.join()

            #Short circuit logic because initially hasattr will be false so interpreter won't check for other condition
            if hasattr(self,'transaction_not_done') and self.transaction_not_done  :

            # float comparison is unreliable so compare int
            # only the update the database when latest_share_value from threads is different from the session_dash dictionaries value 
            # that means the users portfolio value has actually changed during market open timing
            # this also makes sure the user_current portfolio value in database is not updated 
            # when the user has opened the app during post market hours
            # and also during post transaction if user quits the app then again his database won't be updated 
            # because both the values will be same and in transaction the user's database has already been updated
            # it is helpful especially when user buys new share not in portfolio and
            #  if we don't check for this condition then in transaction user would have new share updated
            # but on not checking this condition the new share that had been updated in the transaction will be overwritten by this update with older values on not checking the below condition
                if  int(self.latest_share_value) != int(self.session_dash['current_value']):
                    # update current portfolio value of user in the database
                    update_user(user_id=self.session_dash['id'],key="current_value",value=self.latest_share_value)
                    # update the user's all the individual shares values in the portfolio on exit
                    for share_list in self.update_price_list_on_exit:

                        update_portfolio_latest(self.session_dash['id'],share_list)

            # send the stop_thread signal when user just closes the app post transaction and 
            # daemon thread function is in either in sleep mode where it exits instantly or
            #  before threadpool executor threads are have started working 
            # so the function containing threadpool executor thread will return 
            # before starting the threadpool executor threads so no need to join the threads
            #  because in sleep mode thread will exit instantly 
            self.stop_thread = True 

            # clear the session  on closing the window
            self.session_dash.clear()

            
            self.dashboard_frame.destroy()
        # clear out all the pending events before closing
        self.mster.update_idletasks()
        # quit when user  close the window on from the dashboard
        self.mster.quit()
        self.mster.destroy()

    def flash_message(self, message="Unexpected Error!", fg="dark red"):
        """Display message when the transaction is completed or failed"""
        # create a new flash label every time the function is called because 
        # we are destroying the flash label as well in the same function
        self.flash_label = Label(self.username_frame, text=message, bg=clr_var['frm_bg'], fg=fg,font=clr_var['fontS11b'],
                                  width=45, wraplength=350, justify='center')
        self.flash_label.grid(row=0, column=1, columnspan=2, rowspan=2, padx=(10,5), pady=(10,0))
        self.flash_label.focus_set()
        # cancels pre-existing .after callbacks in order to make new .after callbacks
        if self.flash_after_id:
            self.flash_label.after_cancel(self.flash_after_id)
            self.flash_after_id = None
        # flash_label is removed after displaying for 3 seconds
        self.flash_after_id = self.flash_label.after(3000, self.flash_label.destroy )
        self.username_frame.update()
    def logout(self):
        """logs out of the session by clearing the global self.session_dash dict and going back to login window"""

        # only update the current_value column in the database if the user spends considerable time on the app
        # and user's portfolio value has actually changed due to price fluctuations of the market
        # if the user accidentally logs out the app and portfolio value is not changed then the update function won't take place
        # this condition also  makes sure  database is updateed only when user exits during has not done in transaction recently 
        # and never post transaction because post transaction database is already updated so no need to update the database again on exit

        if  int(self.latest_share_value) != int(self.session_dash['current_value']):
            # only join the thread when no transaction has been done recently  and threadpool threads are running 
            # to wait until the running threadpool threads are finished before exiting app
            if self.transaction_not_done and hasattr(self, "threadpool_execution"):
                if self.threadpool_execution:
                    # since we are joining the thread and we want to make sure the function exits after current loop so set the bool to true 
                    self.stop_thread  = True
                    self.Start_thread.join()
                    # update user's current portfolio value in databas
                    update_user(user_id=self.session_dash['id'],key="current_value",value=self.latest_share_value)
                    # update user's individuals shares value in the portfolio
                    for share_list in self.update_price_list_on_exit:

                        update_portfolio_latest(self.session_dash['id'],share_list)

        # send the signal to the functions in the running thread to return from their function 
        # to close the thread because user is logging out
        self.stop_thread  = True

        # clear the dictionary  on logout
        self.session_dash.clear()

        self.dashboard_frame.destroy()
        #switch to login window
        login_window = self.login_class(self.mster,self.mode)

    def Header_frame(self):
        """sets up the widgets of header"""

        # header frame window
        self.header_frame = Frame(self.dashboard_frame, background=clr_var['wgt_bg'])
        self.header_frame.pack( fill="x")
        

        # header frame widgets
        # make pic buttons does all the widget creation and packing, image rendering,configuration change,tooltip making 
        # together as an atomic process which makes all the buttons appear sequentially and this gives the smoother transition of the buttons
        # because buttons appears at their designated place right from the start and doesn't need to change their position at all 
        # so tkinter has to do less calculation on the position of the widget buttons and 
        # this reduces the time of the buttons appearance on screen and buttons appear on screen smoothly and faster
        def make_pic_buttons(frame, commands,side, img_path,size,text,**kwargs):
            """ makes  the buttons with pictures on them, with decorations,
                responsiveness on hover and tooltip """
            pic_btn  = Button(frame, relief="sunken", cursor="hand2", bg=clr_var['wgt_bg'],
                            activebackground=clr_var['wgt_bg'],border=0,highlightbackground=clr_var['wgt_bg'],
                            highlightcolor=clr_var['wgt_bg'],command=commands)
            pic_btn.pack(side=side, padx=10)
            image_widget(pic_btn,img_path,size,**kwargs)
            config_change(pic_btn, relief1= "flat", relief="sunken")
            tooltip = ToolTip(pic_btn, text = text)
            return pic_btn, tooltip

        # logo button 
        self.logo,self.toollogo = make_pic_buttons(self.header_frame,commands=None,side="left",
                                                    img_path=f"images/stock_logo11.png",
                                                    size=(55,45),text="Welcome",no_colour=True)

        # frame that has  transaction buttons
        self.button_frame = Frame(self.header_frame, background=clr_var['wgt_bg'])
        self.button_frame.pack(side="left",padx=10 )

        def make_buttons(frame,texts, commands,col_no):
            """ transaction buttons which changes shades on hover 
                and has highlighted frame with changed color appear below on hover"""
            buttons = Button(frame, text=texts,font=clr_var['fontM11b'], bg=clr_var['wgt_bg'],fg=clr_var['btn_font_fg'], bd=0,
                                    activebackground=clr_var['shd_bg'],activeforeground=clr_var['btn_font_fg'], highlightbackground=clr_var['wgt_bg'],
                                    relief="sunken",cursor="hand2", command=commands)
            buttons.grid(row=0,column=col_no, ipadx=20, ipady=20)
            # the frame highlight that changes color on hover otherwise its color is same as button giving that highlight appearance look
            frame_below = Frame(frame,bg=clr_var['wgt_bg'],height=3)
            frame_below.grid(row=1,column=col_no)
            # in args mention the other widget  and its options along with values that you want to change
            # in kwargs the mention the same widget and its options along with values as key-value pair that you want to change
            config_change(buttons,frame_below,"bg",clr_var['frm_btn_shd_bg'],clr_var['wgt_bg'], 
                          fg1=clr_var['btn_font_fg1'],fg=clr_var['btn_font_fg'],
                          bg1=clr_var['shd_bg'], bg=clr_var['wgt_bg'], relief1= "flat", relief="sunken")
            return buttons,frame_below
        

        btn1,frm1= make_buttons(self.button_frame,"Quote",self.quote_shares,0)
        btn2,frm2= make_buttons(self.button_frame,"Buy",self.buy_shares,1)
        btn3,frm3= make_buttons(self.button_frame,"Sell",self.sell_shares,2)
        btn4,frm4= make_buttons(self.button_frame,"Add",self.add_money,3)
        btn5,frm5= make_buttons(self.button_frame,"Redeem",self.redeem_money,4)

        # avoiding multiple updates by first making all the buttons, frames and then updating, inorder to get the width of the buttons
        # only one update is needed which will cause the pending deferred drawing calculations and rendering 
        # to happen and making the buttons visible which will then give their actual width in pixels
        #  on the basis of their size on the screen when they appear on the screen
        # also one update gives the smoother transition to opening of the window, 
        # if we use multiple updates then all the updates will happen sequentially and 
        # we can see the movement of the buttons on the screen due to multiple updates happening on the screen 
        # which also increases time to show the window and gives that unordered movement of buttons at  the start
        # one update reduces the time for appearance of the window and does not show the movement of buttons at all
        frm5.update()

        # change the frames width value based on buttons width value
        frm1.config(width=btn1.winfo_width())
        frm2.config(width=btn2.winfo_width())
        frm3.config(width=btn3.winfo_width())
        frm4.config(width=btn4.winfo_width())
        frm5.config(width=btn5.winfo_width())

        # logout button
        self.Logout_btn,tooltip = make_pic_buttons(self.header_frame,commands=self.logout,side="right",
                                            img_path=f"images/logout_logo.png",
                                            size=(40,30),text="Logout")

        # profile image based on session_dash dictionary which gets image from the database on logging in
        profile_image = self.session_dash['profile_image']
        # set the bool to true if we dont want to color the profile image of the user
        no_colour = True
        # if user doesn't have profile image then show the default user image
        if not profile_image:
            profile_image = "default_user.png"
            # color the default image of the user on the theme of the app
            no_colour = False

        # profile button which also shows the profile window when clicked
        self.Profile_btn,self.toolprofile = make_pic_buttons(self.header_frame,commands=self.change_profile,
                                                            side="right", img_path=f"images/{profile_image}",
                                                            size=(40,30),text="Profile", no_colour=no_colour)

        def change_mode():
            """ changes the color mode of the app which changes the  color of the widgets and texts 
                and also changes the mode image of change mode button"""
            global clr_var, clr_var_dark,clr_var_light

            # list of color modes
            mode_clr = ["light_mode","dark_mode"]
            # check if the self.mode does not matches with the color mode in the mode_clr list
            # in order to set the new mode of self.mode which is passed to dashboard window below
            # mode of the app has changed
            for md in mode_clr:
                if md != self.mode:
                    self.mode = md
                    break

            try:
                
                # change the COLOUR_MODE variable stored in the .env file
                # get the .env file path
                dot_env_file = dotenv.find_dotenv()
                # load the current .env file as system environment variables which allows os library functions to work on it             
                dotenv.load_dotenv(dot_env_file)
                # change the color mode of environment variable
                os.environ['COLOUR_MODE'] = self.mode
                # write the color mode string to the .env file on the basis of os.environment color mode
                dotenv.set_key(dot_env_file,"COLOUR_MODE", os.environ['COLOUR_MODE'])            
                """ put the above lines in try/except block and incase of error either
                don't change the mode/rollback the previous mode/ show the error window"""

            except (OSError,IOError )  as e:
                self.flash_message(message="Sorry could not Change the mode right now. Please try again after sometime.")
                return


            # clr_var is a name/variable defined in the file/module scope of dashboardclass 
            # ie despite sharing the name with helpers clr_var , 
            # these two clr_var are different variable/name pointers pointing to the same dict of colors
            # so we need to change the pointer/reference of helpers' clr_var in order to reproduce the change in color mode in all other modules/helpers
            # and we can then use the helpers.clr_var as pointer to change the local clr_var of each module
            # When you import using 'from', you import the current value of the imported symbol and add it to your namespace as defined.
            # You are not importing a reference, you are effectively importing a value.
            # inorder to have reference to original name in the particular module use 'import bar and then use bar.a'
            helpers.clr_var = clr_var_light if self.mode == "light_mode" else clr_var_dark
            clr_var = helpers.clr_var
            
            # update the current_value of session_dash in order to maintain the latest current_value change(latest_share_value) on the dashboard display, 
            # otherwise the dashboard_hightlights would show older values based on session_dash's initial values when user_logged in
            # destroy the current dashboard_frame             
            self.dashboard_frame.destroy()

            # send the signal to stop the previous thread for 
            # stopping the functions running in the previous threads 
            # although the previous thread might run but the functions inside it 
            #  would have been exited from the previous threads
            self.stop_thread = True

            # recreate/redraw the dashboard again with new color values
            # creating new dashboard will  start a new thread to request share price details from iexcloud api
            dashboard_window = Dashboard_window(self.mster,self.session_dash, self.mode,self.login_class)

        # change the color mode button
        self.Change_mode_btn,tooltip = make_pic_buttons(self.header_frame,commands=change_mode,
                                                        side="right", img_path=f"images/{self.mode}.png",
                                                        size=(55,45),text="Change Mode")

    def quote_shares(self):
        """opens the quote modal"""
        modal = Transaction_modal(self.mster, "Quote","Company Symbol", "Get Quote")
        # wait until the quote modal is closed
        self.dashboard_frame.wait_window(modal.transaction_modal)


    def change_highlights_text(self,value_text,user_id, update_value="please mention update value in argument", label1 = False, color=None):
        """ updates the dashboard highlights frames text values"""
        # first change the state of the text to normal to enable insert/delete operation to change the text
        # since we update value to be any number positive, negative or 0 so we have to set default update_value of update value to a string
        # if we set default update_value to None or 0 then condition will always be false and dashboard values won't be update
        # so check for string equality because if update value is not mentioned in the argument of the function the default value won't match with this condition dashboard won't be updated in that case 
        # since we only want to update when user does the transaction the update value is explicitly mentioned in the arguments of function below so proceed further with change
        if update_value != "please mention update value in argument":
            # change the state of text to normal
            value_text.config(state="normal")
            # when label1 is mentioned the only the other label ie. new line in the text, has to change 
            # ex. changing the profit or loss percentage in profit and loss highlight frame instead of changing the profit and loss value
            if label1:
                # delete previous text
                value_text.delete("2.0", "2.end")
                # configure the font and color of the text and insert the new value in the text
                value_text.tag_configure("small",font=clr_var['fontS8b'],foreground=color)
                value_text.insert("2.0",update_value,"small")
                return

            # delete the older value, insert the newer value  
            value_text.delete("1.0", "1.end")
            value_text.insert("1.0", dollar_format(update_value),"big") 
            # disable the text since the text is read-only
            value_text.config(state='disabled')
            return


        if value_text == self.current_cash:
            # the reason for the below function is to make sure all three self.change_highlights_text functions are executed
            # A function executes every line in it unless there is a return statement inside it which breaks the function, 
            # similar like loop which executes every statement inside it unless there is a break statement in it
            # since i am using self.change_highlights_text recursively which has return statement in its base case
            # if i don't use the below  function only the first self.change_highlights_text function will be executed
            #  and the funciton will break/return and other self.change_highlights_text won't be executed
            # through the below function i have isolated the recursive function self.change_highlights_text for all the values below 
            # and each self.change_highlights_text function is called independently/separately with change values for update value
            # at the same time update_values are updated without repeating same steps done before
            # this is same as executing the below function out of the self.change_highlights_text function

            def update_cash_values():
                #change current cash value frame text

                update_current_cash = query_cash(user_id=user_id)[0]
                # update the current_cash highlights text value
                self.change_highlights_text(self.current_cash,user_id=self.session_dash['id'],update_value=update_current_cash)

                # for updating the cash_values we need to make sure the total_investment value is also updated which requires cash_value to calculate total_investment
                # and need to calculate the latest_portf_value for total investment

                # update the latest_portf_value as latest_share_value obtained from the threads or post-transaction
                update_latest_portf_value =   self.latest_share_value 
                update_total_investment = update_latest_portf_value + update_current_cash 
                # change the total_investment highlights text value
                self.change_highlights_text(self.total_investment,user_id=self.session_dash['id'],update_value=update_total_investment)
                # update session_dash cash and current value in order to send the current_cash and current_value values through session_dash dictionary
                #  to dashboard window when user changes color mode
                self.session_dash['cash'] ,self.session_dash['current_value'] = round_format(update_current_cash), round_format(update_latest_portf_value)

            update_cash_values()

        elif value_text == self.invested_value:
            def update_invest_values():
                # since this function is only executed after transaction ie buy and sell
                # for the first transaction buy the latest self.latest_share_value will be always 0
                # since user has made his first purchase of the share the threading needs to start here other the latest portfolio value will never update because threading could not started at the start
                # and in order to start new thread user would have to logout and  then login again after the first purchase
                
                # change the invested_value highlights text value
                update_invested_value = round_format(query_invested_value(user_id=user_id)[0])
                self.change_highlights_text(self.invested_value,user_id=self.session_dash['id'],update_value=update_invested_value)

                # change the current_cash balance highlights text value
                update_current_cash = query_cash(user_id=user_id)[0]
                self.change_highlights_text(self.current_cash,user_id=self.session_dash['id'],update_value=update_current_cash)

                # change the lastest_portf_value  highlights text value
                update_latest_portf_value = self.latest_share_value  
                self.change_highlights_text(self.latest_portf_value,user_id=self.session_dash['id'],update_value=update_latest_portf_value)
                #change profit and loss value frame text
                PL = round_format(update_latest_portf_value - update_invested_value)  
                # when update_invested_value is 0 the division throws Zero division errors
                update_PL_percent = round_format((PL / update_invested_value) * 100) if update_invested_value > 0 else 0
                # change the color and state of text on the basis of profit and loss value
                if PL < 0.0:
                    color = "red"
                    state = "decrease"
                else:
                    color = "green"
                    state = "increase"

                update_PL_percent = f"{abs(update_PL_percent)}% {state}"
                # change profit and loss value
                self.change_highlights_text(self.profit_and_loss,user_id=self.session_dash['id'],
                                            update_value=abs(PL))
                #change profit and loss percent
                self.change_highlights_text(self.profit_and_loss,user_id=self.session_dash['id'],
                                            update_value=update_PL_percent,label1=True,color=color)
                                             

                #change total investment value frame text
                update_total_investment = update_latest_portf_value + update_current_cash #self.total_investment
                self.change_highlights_text(self.total_investment,user_id=self.session_dash['id'],update_value=update_total_investment)

                # since user doesn't have any shares in his portfolio the thread won't be started to all due to no shares price to lookup for
                # after user has made his first purchase start the thread 
                # to get the latest current price of his share in the portfolio from iexcloud api
                if not self.Start_thread and check_market_time(): 
                        self.Start_thread =  threading.Thread(target=self.repeat_current_price_of_shares_owned,
                                                                name="Dashboard Thread", daemon=True) 
                        self.Start_thread.start()


                # update session_dash cash in order to send the current_cash and current_value value 
                # to dashboard window when user changes color mode
                self.session_dash['cash'] ,self.session_dash['current_value'] = round_format(update_current_cash), round_format(update_latest_portf_value)

            update_invest_values()

    def actual_transaction(self,value_lookup,check_balance,portf_class=None,trans_qty=0, current_qty=0):
        """preparing the values to pass as the arguments into transaction_db function
         which does the actual transaction of insert/update the records in the tables in the database """

        # type of transaction:  buy or sell
        if portf_class:
            
            type_trans = "insert" if current_qty == 0 else "update"
            # when negative qty is given as argument that means user wants to sell, 
            # if positive qty is given in the  argument that means user wants to buy
            trans_class_type = "SELL" if trans_qty < 0 else "BUY"
            
            # transaction details are entered in to Transaction class and attributes of transaction class 
            # are then passed on to insert/update share details in the database
            # trans_class encapsulates/groups in trans_class object all the values required
            # to insert into transaction_record table in database
            # so we can just pass trans_class object into Transaction_db function below without needing to pass all the values
            # because attributes of trans_class object will then be used by Transaction_db function
            # for all the values to insert into transaction record table in the database
            trans_class = Transaction(user_id=self.session_dash['id'], symbol=value_lookup['symbol'],
                                      name=value_lookup['name'],share_price=value_lookup['price'],
                                      qty=trans_qty, types=trans_class_type)

            # this works in buy and sell, where in buy qty is positive which makes total_cost positive so we are subtracting from current balance
            # in sell the qty is negative which makes total_cost negative so we are adding to current balance
            check_balance -= trans_class.total_cost

            # this works for insert and update because in insert the current_qty will be 0 initially 
            # and changed to trans_qty value so no need to change the formulat below
            current_qty += trans_qty
            # update the portf_class objects attributes values in order to pass the portf_class object
            # into transaction_db function to insert/update the portfolio_records table in database
            portf_class.share_owned = current_qty
            portf_class.current_price = value_lookup['price']
            portf_class.current_value = round_format(value_lookup['price'] * current_qty)

            # as we need to update the current_value in the user table 
            # so calculate the current total investment value
            portfolio_current_value = round_format((self.latest_share_value + (trans_qty * value_lookup['price'])))

            # transaction db performs the actual transaction of insert/update records in the database
            Transaction_db(trans_class,user_id=self.session_dash['id'], cash=check_balance,
                           current_value=portfolio_current_value,portf=portf_class, portf_status=type_trans)
                

            # the value in the dashboard highlight to change is stored in this variable
            dashboard_highlight_to_change = self.invested_value

        # transaction is either "add" or "redeem"
        else:
            trans_class_type = "REDEEM" if trans_qty =="Redeem" else "ADD"
            # trans_class encapsulates/groups together all the values to insert  
            # into transaction_records table in the database in one single object
            # that we can then just pass one single object into transaction_db function 
            trans_class = Transaction(user_id=self.session_dash['id'],share_price=value_lookup, 
                                        total_cost=value_lookup, types=trans_class_type)
            # in add/redeem case value_lookup is an int and not dictionary as in buy/sell shares case
            check_balance += value_lookup
            portfolio_current_value = round_format(self.latest_share_value )
            Transaction_db(trans_class,user_id=self.session_dash['id'], cash=check_balance,
                           current_value=portfolio_current_value)

            # the value in the dashboard highlight to change is stored in this variable
            dashboard_highlight_to_change = self.current_cash

        

        
        # update the latest portfolio value with transaction cost in order
        #  to display the latest portfolio value on the dashboard  post-transaction asap
        # and also prevent the daemon thread function to delay the 
        # updation of the dashboard dashboard values with older values post transaction 
        self.latest_portfolio_value = portfolio_current_value

        # update share value and session_dash current value so that when user exits the app post-transaction
        #  then his database won't be updated on exit because his database is already updated 
        #  in the transaction above so no need to reupdate his database again on exit
        self.latest_share_value = portfolio_current_value 
        self.session_dash['current_value'] = portfolio_current_value
        
        # when user wants to open the portfolio window asap after transaction 
        # the portfolio table will show the latest values from the database which are updated in the transaction
        # since we are setting this value to [] to over write the thread value 
        # taking the advantage of thread-unsafety characteristics of tkinter 
        # where the same list is being used by both threads  tkinter main thread and daemon thread
        # and both the threads can update the list values anytime without any of the thread knowing about it
        # the portfolio table will have to use database values
        # to show which are the latest valuees of the shares post any transaction
        self.current_price_list_from_thread = []

        # set the bool to false in order to prevent the database to updated again 
        # on logout or closing of the app just post-transaction as 
        # we are already updating the database in the transaction itself and 
        # there might be chance that on closure of the app the database might again be updated/written by older values 
        # due to daemon functions being not finished yet and still has older values in thread
        self.transaction_not_done  = False

        # update the values of the dashboard highlights text post transaction
        self.change_highlights_text(dashboard_highlight_to_change,user_id=self.session_dash['id']) 


    def buy_shares(self ):
        """ opens the buy modal and then waits for the buy modal to exit,
            gets the share symbol and quantity from the buy modal and 
            queries the database to get the share details  and cash balance of the user
            then passes those values into transaction function  
            displays success or error message on transaction completion"""
        
        if not check_market_time():
            self.flash_message(message="Market is closed right Now. Market timings 9:30 a.m. to 4 p.m.")
            return False

        # open the transaction modal in order to get the share details when user intends to buy shares
        modal = Transaction_modal(self.mster, "Buy","Company Symbol", "Buy")

        # wait_window is essential as it halts dashboard window mainloop and all the operations/functions 
        # in it until the toplevel window is closed
        # due to it all the changes caused in the top level window can be recorded ex. the lookup of stock price
        # if we don't use wait_window then we won't be able to record the changes ie stock price and quantity 
        # from the modal because modals execution takes time and all the code below
        # gets run earlier before modals is closed and not after the changes coming from  the toplevel window
        self.dashboard_frame.wait_window(modal.transaction_modal)


        try:
            # when user just opens the modal and closes it without actually entering values in the 
            # entries of the modal so lookup_value will be empty so return from the function
            if not modal.lookup_value: 
                return False
            # store the response from the buy modal in the variable
            value_lookup = modal.lookup_value
            qty = value_lookup['qty']

            check_balance = round_format(query_cash(user_id=self.session_dash['id'])[0])
            if check_balance < value_lookup['price']:
                self.flash_message(message="You have insufficient balance")
                return False

            # portf_buy object will store all the values needed to insert/update the portfolio_records table in the database
            # just need to send portf_buy object into the actual transaction function which 
            # involves the function that updates/insert the values into portfolio_records table in the database
            portf_buy = Portfolio(user_id=self.session_dash['id'],company_symbol=value_lookup['symbol'],
                                  company_name=value_lookup["name"])
            
            # check whether share exist in the portfolio then to update it 
            # or if share does not exist then insert into portfolio records
            check_portfolio = query_portfolio(portf=portf_buy)
            if check_portfolio: 
                self.actual_transaction(value_lookup,check_balance,portf_class=portf_buy, trans_qty=qty, current_qty=check_portfolio[4] )
            else:
                self.actual_transaction(value_lookup,check_balance, portf_class=portf_buy,trans_qty=qty, current_qty=0 )
        
        # only catch sql server based errors which are bound to happen due to connectivity issues
        except (InterfaceError, OperationalError,IntegrityError, Warning) as e:  
            self.flash_message(message="Server Error. Please contact customer care or Try again after sometime.")
            return False


        self.flash_message(message="You have Successfully purchased the share!", fg="#18eddb")
        return True

        
    def sell_shares(self):
        """ opens the sell modal and then waits for the sell modal to exit,
            gets the share symbol and quantity from the sell modal and 
            queries the database to get the share details  and cash balance of the user
            then passes those values into transaction function  
            displays success or error message on transaction completion"""

        if not check_market_time():
            self.flash_message(message="Market is closed right Now. Market timings 9:30 a.m. to 4 p.m.")
            return False

        # portfolio dash list which stores the share symbols which is send to sell modal
        Portfolio_dash = []
        # get the portfolio records of the user from the database
        portf_db = query_portfolio_all(user_id=self.session_dash["id"])
        # add share to  portfolio dash list to show on sell modal as optionmenu
        # only add to the list when there are some shares ie query above does not return None or []
        if portf_db:
            for share in portf_db:
                # make sure only unique shares are appended in the list
                if share not in Portfolio_dash :
                    Portfolio_dash.append(share[1])

            # sort the shares in portfolio dash  list  in ascending order alphabetically 
            # to show on optionmenu in sell modal
            Portfolio_dash.sort()

        # create and open sell modal
        modal = Transaction_modal(self.mster, "Sell","Company Symbol", "Sell",Portfolio_dash)
        # wait for sell modal to close
        self.dashboard_frame.wait_window(modal.transaction_modal)

        
        try:
            # when user exits the sell modal without entering/selecting any values return from the function
            if not modal.lookup_value: 
                return False
            # store the values returned from the sell modal
            value_lookup = modal.lookup_value
            qty = value_lookup['qty']

            check_balance = round_format(query_cash(user_id=self.session_dash['id'])[0])
            # store the values for the portfolio object which will be sent to the transaction function
            portf_sell = Portfolio(user_id=self.session_dash['id'],company_symbol=value_lookup['symbol'],
                                   company_name=value_lookup["name"])

            # check share details in the portfolio of the user
            check_portfolio = query_portfolio(portf=portf_sell) 
            if not check_portfolio:
                self.flash_message(message="You don't have share of the company")
                return False


            if check_portfolio[4] < qty:
                self.flash_message(message="You have insufficient shares")
                return False
            # transaction function performs the complete transaction for selling the shares
            self.actual_transaction(value_lookup,check_balance,portf_class=portf_sell,trans_qty=(-1 * qty), current_qty=check_portfolio[4] )
        # only catch sql errors which will happen due to connectivity issues
        except (InterfaceError, OperationalError, IntegrityError, Warning) as e: 
            self.flash_message(message="Server Error. Please contact customer care or Try again after sometime.")
            return False

    
        self.flash_message(message="You have successfully sold the share!", fg="#18eddb")
        return True

    def add_money(self):
        """ opens the add modal and then waits for the add modal to exit,
            gets the share symbol and quantity from the add modal and 
            queries the database to get  cash balance of the user
            then passes those values into transaction function  
            displays success or error message on transaction completion"""

        # open the add modal and wait for it to close
        modal = Transaction_modal(self.mster, "Add Money","Amount", "Add")
        self.dashboard_frame.wait_window(modal.transaction_modal)
       
        try:
            # return if user does not provide any values in the add modal
            if not modal.lookup_value: 
                return False
            # store the response from add modal in the variable
            value_lookup =  modal.lookup_value

            check_balance = round_format(query_cash(user_id=self.session_dash['id'])[0])
            self.actual_transaction(value_lookup,check_balance, trans_qty= "Add")

        except (InterfaceError,  OperationalError, IntegrityError, Warning) as e:
            self.flash_message(message="Server Error. Please contact customer care or Try again after sometime.")
            return False


        self.flash_message(message="Success added money into the account!", fg="#18eddb")
        return True



    def redeem_money(self):
        """ opens the redeem modal and then waits for the redeem modal to exit,
            gets the share symbol and quantity from the redeem modal and 
            queries the database to get cash balance of the user
            then passes those values into transaction function  
            displays success or error message on transaction completion"""

        # opens the redeem modal and wait for modal to close
        modal = Transaction_modal(self.mster, "Redeem Money","Amount", "Redeem", clr_var)
        self.dashboard_frame.wait_window(modal.transaction_modal)

        try:
            # return if user has not provided any value in the redeem modal
            if not modal.lookup_value: 
                return False
            # store the response from redeem modal into variabl
            value_lookup =  modal.lookup_value

            check_balance = round_format(query_cash(user_id=self.session_dash['id'])[0]) 
            if check_balance < value_lookup:
                self.flash_message(message="You have insufficient balance")
                return False

            self.actual_transaction((-1 * value_lookup),check_balance, trans_qty="Redeem" )
        except ( InterfaceError, OperationalError, IntegrityError, Warning) as e: 

            self.flash_message(message="Server Error. Please contact customer care or Try again after sometime.")
            return False

        self.flash_message(message="Successfully redeemed money from the account!", fg="#18eddb")
        return True


    def change_profile(self):
        """ pack forgets the main frame and creates the profile window frame"""
        def pack_frame(*args):
            """destroy the profile window and repacks the main frame and show_trans_data frame"""
            self.profile_frame_window.destroy()
            # pack mainframe and show_trans_data frame
            self.main_frame.pack(side="left",padx=(10,5))
            self.show_trans_data0.pack(side="left",pady=(65,0))
            # since main frame is loaded then switch the command of profile btn
            #  to execute the change profile function when clicked again
            self.Profile_btn['command'] = self.change_profile
            # change the tooltip text for profile and logo button
            self.toollogo.text = "Welcome"
            self.toolprofile.text = "Check Profile"
            # tooltip = ToolTip(self.Profile_btn, text = "Check Profile")

        #pack_forget works here because main_frame is already created and we can hide it from the screen
        self.main_frame.pack_forget()
        self.show_trans_data0.pack_forget()

        # bind the pack frame function on logo to display main frame when clicked
        self.logo.bind("<Button-1>", pack_frame)
        # change the command of profile button to display main frame when clicked again
        self.Profile_btn['command'] = pack_frame

        # change the text of the tooltip object for profile button and logo button
        self.toollogo.text = "Back to Dashboard"
        self.toolprofile.text = "Back to Dashboard"

        # create profile window 
        # recreate the profile window so that the all the children's positions are maintained
        # since the profile window is not created till this line 
        # and the profile window is created in the below lines
        # with pack_forget there seem to some miscalculations 
        # when pack is restored which changes the alignment of the children's positions
        # so better destroy and recreate the frame which does not
        # consume much memory and not causes memory leak
        # it is better to maintain this way
        # we can destroy the profile window and recreate because 
        # this function literally creates the profile window
        # in this function we create all the profile window's frame 
        # and its children so all the alignment of the widgets are intact
        self.profile_frame_window = Frame(self.main_frame0,bg=clr_var['frm_bg'])
        self.profile_frame_window.pack()

        self.profile_title_frame = Frame(self.profile_frame_window,  bg=clr_var['frm_bg'] )
        self.profile_title_frame.grid(row=0, columnspan=2,pady=(0,10), sticky="w")
        self.profile_title = Label(self.profile_title_frame,text="Profile",font=clr_var['fontS14'],
                                    bg=clr_var['frm_bg'], fg=clr_var['ttl_fg'])
        self.profile_title.grid(row=0,  column=0,pady=(10,0),sticky="w")
        breadcrumbs = Label(self.profile_title_frame,text="Home / Profile",font=clr_var['fontS10'],bg=clr_var['frm_bg'], fg=clr_var['brd_crm'])
        breadcrumbs.grid(row=1,column=0,sticky="w")

        self.profile_picture()
        self.profile_details()

    def profile_picture(self):
        """ create profile picture frame containing profile image,profile name,
            profile picture upload and delete button """        

        self.profile_picture_frame = Frame(self.profile_frame_window,width=150,height=220,
                                            highlightbackground=clr_var['wgt_bg'],highlightthickness=2,
                                            bg=clr_var['wgt_bg'])
        self.profile_picture_frame.grid(row=1,column=0,ipadx=5, ipady=5,sticky="w")
        self.profile_picture_frame.grid_propagate(0)

        self.image_label = Label(self.profile_picture_frame,bg=clr_var['frm_bg'])
        self.image_label.grid(row=1, columnspan=2, column=0, padx=10, pady=(48,0))

        self.profile_name = Label(self.profile_picture_frame,text=self.session_dash['username'], 
                                    font=clr_var['fontS11b'],bg=clr_var['wgt_bg'], fg=clr_var['btn_font_fg'])
        self.profile_name.grid(row=2, column=0,columnspan=2,pady=(5,5))

        self.profile_picture_upld_btn = Button(self.profile_picture_frame, text="Upload ", compound="right",
                                                activebackground=clr_var['wgt_bg'],bg=clr_var['wgt_bg'], fg=clr_var['btn_font_fg'],
                                                relief="sunken",bd=0, cursor="hand2", command=self.upload_file)
        self.profile_picture_upld_btn.grid(row=3, column=0, padx=(15,0), pady=(0,15))
        # image to be displayed on profile picture upload button and responsiveness  on hover
        image_widget(self.profile_picture_upld_btn,"images/edit_icon.png",(17, 17))
        config_change(self.profile_picture_upld_btn,relief1="flat", relief="sunken")

        self.profile_picture_delt_btn = Button(self.profile_picture_frame, state='disabled', text= "Delete ", compound="right",
                                                bg=clr_var['wgt_bg'],fg=clr_var['btn_font_fg'], relief="sunken",bd=0,
                                                activebackground=clr_var['wgt_bg'],cursor="hand2", command=self.delete_file)
        self.profile_picture_delt_btn.grid(row=3, column=1, padx=15, pady=(0,15))
        # image to be displayed on profile picture delete button and responsiveness  on hover
        image_widget(self.profile_picture_delt_btn,"images/bin.png",(17, 17),color="red")
        config_change(self.profile_picture_delt_btn,relief1="flat", relief="sunken")

        # set the user image
        self.profile_img()

    def profile_img(self):
        """ gets the imagefile from session dictionary and changes the profile picture 
            and profile button image as per the profile image from session dictionary """
            
        try:
            # using session_dash profile image instead querying the database to get the profile image helps 
            # in avoiding unnecessary querying which is not safe all the time due to server connectivity issues and 
            # since we are already sending the profile image into session_dash dictionary 
            # when user logs in the app or the user uploads the profile picture in the app
            # the string of imagefile name is already there in session_dash dict i.e. in the memory already 
            # and data retrieval from dict in memory is much faster time than from querying the database  
            image_file = self.session_dash['profile_image']

            # when user has a profile image then show the image without coloring the image
            no_colour = True
            # enable the delete button when there is image file in the database
            # to give the user the option to delete his profile image
            self.profile_picture_delt_btn['state'] = 'normal'
            if  not image_file:
                image_file = "default_user.png"
                # default user image color will be as per the theme/mode of the app so it has to be colored
                no_colour = False
                
                # disable the default button on default user  image
                self.profile_picture_delt_btn['state'] = 'disabled'

            # set the profile image on image label            
            image_widget(self.image_label,f"images/{image_file}",(100,100), no_colour=no_colour)   

            # set profile image on the button
            image_widget(self.Profile_btn,f"images/{image_file}",(40,30), no_colour=no_colour)   

        except FileNotFoundError as e:
            messagebox.showinfo(title="File not Found", message="Sorry could not find the file. Please try again later ")
            #set the profile image and profile button image to default user
            self.session_dash['profile_image'] = None
            self.profile_img()
            return False


    def upload_file(self):
        """saves file to local directory
            saves the file to database"""

        # file types to show in askopenfilename dialog and to accept
        f_types = [('PNG Files','*.png'),('Jpg Files', '*.jpg')]

        try:

            current_dir = os.getcwd()
            # dialog box returns the file directory path of the selected image
            filename = filedialog.askopenfilename(initialdir=current_dir, title="Select Image",\
                                                    filetypes=f_types)
            # make sure filename is not empty and has a valid file directory path
            if not filename: 
                messagebox.showinfo(title="File not selected", message="File not selected")
                return False
            # copy the file from upload file source to path/directory/file to save destination
            # just mentioning the directory will copy the original file to the destination 
            # and no need to make a new file to copy the upload file into
            saved_image = shutil.copy(filename, f"{current_dir}/images/")

            # extract the file name from the path
            path, file = os.path.split(saved_image)
            
            # update the file to the database
            update_user(user_id=self.session_dash['id'],key="profile_image",value=file)

        # catch server/database connectivity error
        except (InterfaceError, OperationalError,  Warning) as e:
            messagebox.showinfo(title="Server Connectivity problem", message="Sorry there is problem in server connectivity. Please try again later")
            return False
        
        except OSError as e:
            messagebox.showinfo(title="System Connectivity problem", message="Sorry could not upload the file to the device. Please try again later.")
            return False

        else:
            #  on successful updation of the uploaded imagefile to the database and copying of the imagefile into the directory
            # update the session_dash profile image with the newly updated imagefile name so that in profile_img function
            #  that image is then retrieved,opened and set as profile picture and image of the profile button
            # and also to preserve the new image file when user changes the color mode after uploading new profile image,
            # show the new profile image when color mode is changed
            self.session_dash['profile_image'] = file

            # set the image on the file picture and profile button
            self.profile_img()
            messagebox.showinfo(title="Profile picture update", message="Profile picture updated successfully")


    def delete_file(self):
        """remove the image from the directory
            remove the new image from the database and set it to NULL
            set the default profile image and profile btn image with default user image """
        # ask for confirmation to user before deletign the profile image
        response = confirmation_message("Profile Picture", "Delete")
        if not response:
            return False
        try:
            # get the current image file string from the session dash dictionary
            image_file = self.session_dash['profile_image']

            # check if the name of the image is there in all the images
            # in the directory in order to remove the original and 
            # resized version of the image from the directory
            for image in os.listdir(os.getcwd() + "/images/"):
                if image_file[:-4] in image:
                    os.remove(os.getcwd() + "/images/" + image)
            # update the database,the default value  of value is None in update_user function so no need to put it in the argument
            update_user(user_id=self.session_dash['id'],key="profile_image")
            # query to check if the profile picture deleted or not
            user_query_latest = query_user(key="id", value=self.session_dash['id'])[4]
            if user_query_latest:
                messagebox.showinfo(title="Profile picture delete", message="Profile picture not deleted. Please Try again.")


        except (InterfaceError, OperationalError, IntegrityError, Warning) as e:
            messagebox.showinfo(title="Server Connectivity problem", message="Sorry there is problem in server connectivity. Please try again later")
            return False
        except OSError as e:
            messagebox.showinfo(title="System Connectivity problem", message="Sorry could not upload the file to the device. Please try again later.")
            return False
        else:
            # only set the session_dash profile image to None  since the user has deleted the profile picture
            #  and change the profile to default user to display it on the dashboard
            #  when   the image file is successfully removed from the directory and updated the database to NULL
            # set the session_dash profile image to None in order to
            # show colored image of default user, if we save deafult_user in session dash 
            # then check profile image condition on in profile_btn will be false 
            # and dashboard will show colorless default user image when color mode of the app is changed
            self.session_dash['profile_image'] = None
            self.profile_img()
            messagebox.showinfo(title="Profile picture delete", message="Profile picture deleted successfully")

    def profile_details(self):
        """ makes the widgets in the profile details frame"""

        #profile details window 
        self.profile_details_frame = Frame(self.profile_frame_window,bg=clr_var['wgt_bg'],
                                           width=320,height=220) 
        self.profile_details_frame.grid(row=1,column=1,ipadx=5, ipady=5,sticky="e")
        self.profile_details_frame.grid_propagate(0)

        self.profile_details_title = Label(self.profile_details_frame, text="Profile Overview",font=clr_var['fontS13'],fg=clr_var['ttl_fg'],bg=clr_var['wgt_bg'])
        self.profile_details_title.grid(row=0, column=0, columnspan=3, padx=5, pady=(10,5), sticky="w")
        profile_separator = ttk.Separator(self.profile_details_frame, orient='horizontal', )
        profile_separator.grid(row=1,column=0,columnspan=3,  pady=5,sticky="ew") 

        def profile_widgets(frame, rows=2,text1=None, text2=None):
            """ makes the field_label , default text on the entry , 
                entry on which user can edit his information
                and edit button on the side of entry and 
                pass on all the widgets to change_details function 
                which actaully changes the details of the user"""
            field_label = Label(frame, text=text1,font=clr_var['fontS11b'],width=10,
                                 fg=clr_var['ttl_fg'],bg=clr_var['wgt_bg'],anchor="w")
            field_label.grid(row=rows,column=0,padx=5,pady=5, sticky="w")
            default_entry_lbl = Label(frame,name=text1.lower().strip(),text=text2,font=clr_var['fontS10'],width=22,
                                    fg=clr_var['btn_font_fg'],bg=clr_var['wgt_bg'],anchor="w") 
            default_entry_lbl.grid(row=rows,column=1,padx=5,pady=5,sticky="w")

            field_entry = Entry(frame,name=f"{text1.lower().strip()}_entry", relief="flat",font=clr_var['fontS10'],insertbackground=clr_var['btn_font_fg'],
                                 fg=clr_var['btn_font_fg'],width=22,bg=clr_var['wgt_bg']) 

            edit_btn = Button(frame,relief="sunken",bg=clr_var['wgt_bg'],cursor="hand2",
                                highlightbackground=clr_var['wgt_bg'],bd=0,activebackground=clr_var['wgt_bg'])
            image_widget(edit_btn,"images/edit_icon.png",(17,17),color="cyan")
            edit_btn.grid(row=rows,column=2,padx=1,sticky="w")
            config_change(edit_btn,relief1="flat", relief="sunken")
            tooltip = ToolTip(edit_btn,text= "Edit")
            edit_btn.bind("<Button-1>",lambda event, lbltext = field_label.cget("text"),\
                                                lbl=default_entry_lbl,\
                                                entr=field_entry,\
                                                btn=edit_btn,\
                                                row=rows:self.change_details(event,lbltext,lbl,entr,btn,row))

        profile_widgets(self.profile_details_frame,rows=2,text1="Username: ",
                        text2=self.session_dash['username'])
        profile_widgets(self.profile_details_frame,rows=3,text1="Email: ", 
                        text2=self.session_dash['email'])
        profile_widgets(self.profile_details_frame,rows=4,text1="Password: ",
                        text2="Change Password?")


        # make the error label to be used display label
        self.error_label = Label(self.profile_details_frame, text="abc", bg="red",fg=clr_var['btn_font_fg1'])
        # bool to keep state of validation of email, and password
        self.validation_check = []
        self.stored_arguments = []
        self.regex_message = ""
        self.check_message = False
        self.after_id = None

    def display_label(self,textt,backgrd,row):
        """ maps and displays error label through and shows the error message by changing the configuration and
            then after few seconds unmaps and makes error label disappear"""
        
        # cancel any previous after callbacks and set after_id variable to None in order to store new after id
        if self.after_id :
            self.error_label.after_cancel(self.after_id)
            self.after_id = None
        
        self.error_label.config(text=textt,fg=backgrd,bg=clr_var['wgt_bg'],font=clr_var['fontS9b'])
        self.error_label.grid(row=row, column=1,columnspan=2,padx=(5,0),pady=5,sticky="w")
        
        
        # get the after id to keep track of .after() callbacks for error display label
        self.after_id = self.error_label.after(2300,  self.error_label.grid_forget) 

    def check_conditions(self,lbl,entr,row,lbltext,btn): 
        """check the details provided by user matches the conditions
            and then sends updates the user details through update_details function
            or show the error message if any errors"""
        
        key = lbltext
        update = "update"

        # when entry is blank display error message and return
        if not  entr.get():
            self.display_label(f"Please enter {key} ", "magenta",row)
            return
        
        def update_details():
            """ ask for confirmation of the transaction, updates the database,
            shows error message if any, sets the default entry label on field and also update
            session_dash dictionary which preserves the changed details and passes onto other functions """
            if confirmation_message(key, update):
                try:
                    user_query = query_user(key, entr.get())
                    # if user_query found then duplicate is already available so return from the function
                    if user_query:
                        self.display_label(f"{key} already taken", "dark red",row)
                        return False

                    update_user(user_id=self.session_dash['id'],key=key,value=entr.get())

                # catch the server error and display error message
                except (InterfaceError, OperationalError, IntegrityError, Warning) as e:
                    self.display_label("Server Error. Please try again after later.", "red",row)
                    return False

                lbl.config(text=entr.get())
                # set the session_dash username to the new username after updating the username
                self.session_dash[key] = entr.get()
                self.display_label(f"successfully changed {key}", "blue",row)

            else:
                self.display_label(f" {key} not changed", "purple",row)

        
        if "username" in lbltext:
            update_details()

            # update the profile name and also the name on the dashboard on updating the username
            self.profile_name.config(text=self.session_dash['username'])
            self.username_label.config(text=f"Welcome, {self.session_dash['username']}")

        elif "email" in lbltext:
            # condition is true only when email matches regex pattern in self.regex_check function
            if "not" not in self.regex_message :
                update_details()
            else:
                self.display_label(f"{self.regex_message}", "dark red",row)

        elif "password" in lbltext:
            # condition is true only when password matches regex pattern in self.regex_check function
            if "not" not in self.regex_message :
                # self.check_message is true only when confirmation password
                # also matches the password in self.regex_check function
                if self.check_message :
                    update_details()
                else:
                    self.display_label("Passwords not match", "dark red",row)
            else:
                self.display_label(f"{self.regex_message}", "dark red",row)

        

    def change_details(self,event,lbltext,lbl, entr,btn,row):
        """ when user clicks the edit button of a particular field for the first time
            function removes the previous field's entry and restores the default text label in the previous field
            and also for current field removes the default entry label and shows the entry widget
            for user to enter his details to change in his profile
            and if password field's edit button is pressed then creates confirm password field, 
            at the end of function recursively resets the arguments for edit button's change_details function
            so that next time when user clicks the edit button for the same field again the function 
            does the validation steps through functions check_conditions and regex_check function 
            and then removes the entry widget and sets back the default entry label
            and also show the any error message for error
             """
        # field->  contains field_label, default label on entry, field_entry, edit button
        # ex email field -> email label, change email? label, email entry, edit button for email
        if lbltext not in self.stored_arguments:
            
            # store all the arguments of current field's edit btn's change_details function
            temp_list = [lbltext,lbl,entr,btn,row]

            # extend the list to append multiple items together 
            self.stored_arguments.extend(temp_list)

            # check if the user has pressed the edit button of the same field 
            # ie. when len < 5 becaause above self.stored_arguments only takes values from unique field and not same field
            # if user has pressed the edit button of the other field  ie. len>5, then 
            # reset the arguments of callback change_details function of previous fields button's event binding
            if len(self.stored_arguments)>len(temp_list): 
                
                # previous field
                # make sure the previous field had its changed configuration open
                #  ie. entry was showing instead of default label of the previous field
                # since we have already stored the arguments  of 
                # the previous field edit button's change_details function in stored_arguments above and
                # validate_lbl text only takes unique field values only so the newer configuration 
                # of the previous field would have never been stored inthe stored_arguments anyway 
                # even if the user clicks on the edit button again the the newer configuration/arguments 
                # of the same field's edit button those arguments will never be saved in the stored_arguments  list
                # so  no further check is necessary just  reset the previous field
                self.stored_arguments[3].unbind("<Button-1>")
                # resets the previous field's  btn's change_details function to its original configuration/arguments
                self.stored_arguments[3].bind("<Button-1>",lambda event, lbltext=self.stored_arguments[0],
                                                                lbl=self.stored_arguments[1],entr=self.stored_arguments[2],
                                                                btn=self.stored_arguments[3], row=self.stored_arguments[4]:
                                                                self.change_details(event,lbltext, lbl,entr,btn,row))
                
                # clear the entered details if any from the previous field's entry
                self.stored_arguments[2].delete(0,"end")
                # remove the entry of the previous field 
                self.stored_arguments[2].grid_remove()
                # restore  default label in the previous field
                self.stored_arguments[1].grid()


                # only clear the previous field's  edit btn's change_details configuration/arguments from self.stored_arguments list
                # the remaining items in the list are current field's edit btn's change_details configuration/arguments
                # when next time edit btn is pressed the current fields edit btn's configuration/argument is deleted 
                # and other fields configuration will remain in the self.stored_arguments list
                del self.stored_arguments[0:5]
                
        # when self.validation_check is populated with items and the user has not updated the items
        # reset the self.validation_check
        # when the user goes to other items ex. from username to email or email to password
        #  then reset the self.validation_check
        self.validation_check.clear()
        
        # clear all the previous opened error labels
        self.error_label.grid_forget()

        # current field
        # grid_remove the default label for the current field in order to replace it with entry later
        lbl.grid_remove()

        # set/grid/map the entry for the current field
        entr.grid(row=row,column=1,padx=5,pady=5,sticky="w")
        # set the focus on the entry so the user can start to enter the details directly 
        entr.focus_set()

        # when user has clicked the edit button for the first time for email
        if "email:" == lbl._name : 
            # bind the keyrelease event on entry to check for regex pattern using callback
            self.validate_email = partial(self.regex_check,entr)
            entr.bind("<KeyRelease>", self.validate_email)

        if "password:" == lbl._name :
            # create confirm password grid with label and entry 
            self.profile_conf_password_label = Label(self.profile_details_frame, text="Conf pass: ",
                                                     font=clr_var['fontS11b'],width=10,fg=clr_var['ttl_fg'],bg=clr_var['wgt_bg'],anchor="w")
            self.profile_conf_password_entry = Entry(self.profile_details_frame, relief="flat",
                                                    font=clr_var['fontS10'],width=22,
                                                    bg=clr_var['wgt_bg'],fg=clr_var['btn_font_fg'],
                                                    insertbackground=clr_var['btn_font_fg'])

            self.profile_conf_password_label.grid(row=row+1,column=0,padx=5,pady=5, sticky="w")

            self.profile_conf_password_entry.grid(row=row+1,column=1,padx=5,pady=5, sticky="w")
            # bind the keyrelease event on entry to check for regex pattern using callback
            self.validate_password = partial(self.regex_check,entr)
            entr.bind("<KeyRelease>", self.validate_password)
        
        # when the user has clicked the edit button of the same password field for the next time 
        else:

            # when the user clicks the edit button of the same password field again
            #  or clicks on the edit button of another field then destroy the below 
            # since both of these widgets are created inside the function 
            # they are not accessed when the edit button is first clicked and 
            # they are only accessed and destroyed when the user clicks
            #  the edit button of the same widget again
            if hasattr(self,'profile_conf_password_label') and hasattr(self,'profile_conf_password_entry'):
                self.profile_conf_password_label.destroy()
                self.profile_conf_password_entry.destroy()


        # when user clicks the edit button of the same field again then follow this logic
        if "entry" in lbl._name:
            lbltext = lbltext.replace(": ", "").lower()
            #calculate the grid size in order to show the error message if any  at the end of all the fields
            self.last_row = self.profile_details_frame.grid_size()[1]
            # check the details provided by user are already in the database 
            # and if details are unique then update the database or show the error message if any errors
            self.check_conditions(entr,lbl,self.last_row,lbltext,btn)

            # clear the entry after getting the data and submitting it for validation
            lbl.delete(0, 'end')

       
        # first time when user presses the edit button, the default entry label is removed  
        # and entry is shown for the user to provide new details in entry widget to edit his profile
        # set the new arguments to edit button so that next time user presses the edit button again 
        # the user's details gets update when user has provide the new details
        #  or error message is shown if user has not provided details  or provided wrong details
        btn.unbind("<Button-1>")
        btn.bind("<Button-1>",lambda event, lbltext=lbltext, lbl=entr,entr=lbl,btn=btn,
                                row=row:self.change_details(event,lbltext, lbl,entr,btn,row))


    def regex_check(self,entr,event):
        """ gets the input from the user , sets up,compile regex pattern and find match of input from user
            with regex pattern and then displays match or not match message"""

        # this gives the current grid size when the event/button-click  has taken place
        # this captures any change in the gridsize like increase or decrease the row
        # this helps in always maintaining the errorlabel to the last row 
        # because last row will change if there is change in grid size
        self.last_row = self.profile_details_frame.grid_size()[1] 

        if "email" in entr._name:
            # get entered email from entry,set the regex pattern
            pattern_text = entr.get()
            reg_regular_expression = str(r"^[\w\.-]+@([\w-]+\.)+[\w-]{2,4}$")
            # label_text stores message to send to self.regex_messgage
            label_text = {"match":"Email match pattern","not_match": "Email does not match pattern"}
            
            if "email" not in self.validation_check:

                # clearning self.validation checks in only keeping one item in the list
                # ex in email regex_check using self.validation_check.clear we can clear previous items like 'password' from the list
                # this is useful especially when user is entering password and then suddenly clicks on edit button for email
                # without changing the password at all but self.validation check list would have
                #  had 'password' in the list which is now not necessary because user now wants to change email instead
                # so clear the validation_check list and then append 'email' onto list to keep track of email regex pattern now
                self.validation_check.clear()
                self.validation_check.append("email")

        elif "password" in entr._name:

            pattern_text = entr.get()
            reg_regular_expression = str(r"^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[@$!%*#?&])[A-Za-z\d@$!#%*?&]{8,20}$")
            label_text = {"match":"Password match pattern","not_match":"Password does not match pattern"}

            self.match_password = partial(self.check_password,entr,self.profile_conf_password_entry)
            self.profile_conf_password_entry.bind("<KeyRelease>", self.match_password)

            if "password" not in self.validation_check:
                # if user was updating email and midway goes back to password from email without updating email
                # and then email would have been in validation_check list so clear the list
                #  and append password and not_match to validation_check list
                self.validation_check.clear()
                self.validation_check.append("password")
                self.validation_check.append("not match")

        # compile regex and find the pattern match
        pat_pattern = re.compile(reg_regular_expression)
        pat_match = pat_pattern.findall(pattern_text)
        #validating conditions
        if pat_match: 
            # display pattern match message
            self.display_label(label_text['match'],"green",self.last_row)
            # set the regex_message which will be shown when user
            #  successfully updates the entries on clicking edit button again
            self.regex_message = label_text['match']
            # clear up the validation_check list on pattern_match
            if "email" in self.validation_check:
                self.validation_check.remove("email")
            elif "password" in self.validation_check:
                self.validation_check.remove("password")
        else:
            # when their is no pattern match display error message and also set regex_message 
            # with error message so if user clicks on edit button 
            # despite no pattern match the entries do not get updated and show the error message then too
            self.regex_message = label_text['not_match']
            self.display_label(label_text['not_match'],"red",self.last_row)
            return False

    def check_password(self, passwd,conf_passwd,event):
        """ checks if the password has matched regex pattern
            then checks if the confirm password matches with password
            displays error message if not match"""
        if "not" not in self.regex_message :
            if passwd.get() == conf_passwd.get():
                self.display_label("Passwords match","green",self.last_row)
                self.validation_check.remove("not match")
                # check_message is used in check_conditions function before updating the password in the database
                self.check_message = True
            else:
                self.check_message = False
                self.display_label("Passwords not match","red",self.last_row)
        else:
            self.display_label("Passwords not match Pattern","red",self.last_row)
        return False

    def Main_frame(self):

        # the main frame window
        self.main_frame0 = Frame(self.dashboard_frame, background=clr_var['frm_bg'])
        self.main_frame0.pack( fill="both")

        self.main_frame = Frame(self.main_frame0, background=clr_var['frm_bg'])
        self.main_frame.pack(side="left",padx=(10,5))


        # widgets inside the main frame
        self.username_frame = Frame(self.main_frame,  bg=clr_var['frm_bg'], width=570,height=60)
        self.username_frame.grid(row=0, columnspan=3, sticky="w")
        self.username_frame.grid_propagate(0)
        self.username_label = Label(self.username_frame, text=f"Welcome, {self.session_dash['username']}", font=clr_var['fontS14'],
                                    bg=clr_var['frm_bg'], fg=clr_var['ttl_fg'], )

        self.username_label.grid(row=0, column=0, pady=(10,0), sticky="w")
        breadcrumbs = Label(self.username_frame,text="Home / Dashboard",font=clr_var['fontS10'],bg=clr_var['frm_bg'], fg=clr_var['brd_crm'])
        breadcrumbs.grid(row=1,column=0, sticky="w")

        self.body_main_frame = Frame(self.main_frame, highlightbackground=clr_var['frm_bg'],
                                     background=clr_var['frm_bg'])
        self.body_main_frame.grid(row=1, rowspan=2, columnspan=3,sticky="w")


        def dash_frames(frame,rows=1,cols=0,text1=None,text2=None,text3=None,imagefile=None, label1=False,color=None):
            """makes dashboard highlights frames which shows the highlights of the user's
                total portfolio and investment like 
                invested value,current portfolio value, profit and loss,cash balance,
                total investment value on the dashboard"""
            highlight_frame = Frame(frame,  bg=clr_var['wgt_bg'],highlightbackground=clr_var['frm_bg'],
                                    highlightthickness=3)
            highlight_frame.grid(row=rows,column=cols,padx=(0,10),pady=(10,0), sticky="w")
            # this makes the highlights frame appear bigger when hovered over it
            # by just changing highlightbackground which changes the color from background's main frame's color to 
            # highlight frame's color on hover giving the appearance of largness on over making it feel responsive
            config_change(highlight_frame, highlightbackground1=clr_var['wgt_bg'],
                          highlightbackground=clr_var['frm_bg'])
            
            title_label = Label(highlight_frame, text=text1,font=clr_var['fontS11'], fg=clr_var['btn_font_fg'],
                                            background=clr_var['wgt_bg'],anchor="w",width=17)
            title_label.grid(row=0,columnspan=2,column=0,pady=10, padx=10, sticky="w")

            icon_image = Label(highlight_frame,bd=0,bg=clr_var['wgt_bg']) 
            icon_image.grid(row=1,rowspan=2,column=0,sticky="w",padx=(10,0), pady=(0,10))
            image_widget(icon_image,imagefile,(40,35),color=clr_var['btn_shd_bg'])

            # highlights value to show on the dashboard
            value_label = Text(highlight_frame,width=13,height=1,font=clr_var['fontS11'],
                                bg=clr_var['wgt_bg'],bd=0,cursor="arrow",selectbackground=clr_var['wgt_bg'])
            value_label.grid(row=1,column=1,rowspan=2, padx=(10,10),pady=(0,10),sticky="w")
            value_label.tag_configure("big",font=clr_var['fontS13'],foreground=clr_var['ttl_fg'],)
            
            def handle_double_click(event):
                """  prevents default selection of the whole frame when left clicked on the text"""
                return "break"

            value_label.bind("<Button-1>", handle_double_click)
            value_label.insert("1.0",text2, "big")
            # shows smaller details ex in profit and loss shows the profit and loss percentgae
            if label1:
                value_label['height'] = 2
                value_label.tag_configure("small",font=clr_var['fontS8b'],foreground=color)
                value_label.insert("end","\n"+text3,"small")
            # disable text since the highlight frame is read-only
            value_label.config(state='disabled')

            return value_label

        # get total invested value in the portfolio by the user
        valu = query_invested_value(user_id=self.session_dash['id'])[0]
        
        # only when new user does not have any shares in his portfolio 
        # the query will return none to valu so set the valu to 0 
        invested_value = round_format(valu)  if valu else 0
        self.invested_value = dash_frames(self.body_main_frame,1,0,"Invested Value ",
                                          dollar_format(invested_value),imagefile="images/invested_value.png")
        
        # get the current value of the portfolio of the user
        self.latest_share_value = round_format(self.session_dash['current_value'])
        self.latest_portfolio_value = round_format(self.latest_share_value)

        self.latest_portf_value = dash_frames(self.body_main_frame,1,1,"Current Portfolio Value ",
                                                dollar_format(self.latest_portfolio_value),
                                                imagefile="images/portfolio_value.png",)

        PL = round_format(self.latest_portfolio_value - invested_value)   
        PL_percent = round_format((PL / invested_value) * 100) if invested_value > 0 else 0
        if PL < 0.0:

            color = "red"
            state = "decrease"
        else:

            color = "green"
            state = "increase"

        self.profit_and_loss = dash_frames(self.body_main_frame,1,2,"Profit and Loss",dollar_format(PL),
                                            f"{abs(PL_percent)}% {state}", label1=1,
                                            imagefile="images/profit_coins.png",color=color)

        
        current_cash = self.session_dash['cash']
        self.current_cash = dash_frames(self.body_main_frame,2,0,"Current balance " ,
                                        dollar_format(current_cash),imagefile="images/wallet.png",)

        total_investment = self.latest_portfolio_value + current_cash #self.total_investment
        self.total_investment = dash_frames(self.body_main_frame,2,1,"Total Investment Value" ,
                                            dollar_format(total_investment),imagefile="images/bank_icon.png",)

        # it is necessary to update the main_frame before making show_trans_data frame 
        # so that tkinter does not uses its default configuration calculation and uses new configuration instead
        # when we do the update here the tkinter will first calculate and
        #  display the position of the widgets inside main_frame
        # this pauses the further execution until update is complete, 
        # then when we make show_trans_data frame tkinter doesn't have 
        # to calculate the main_frame widget/frames position again
        # so we kind of make app start with a subtle delay but it avoids the flashing 
        # when logging in or during changing the color mode of the app
        self.main_frame.update()

        # contains the widgets/buttons that show the transaction history,portfolio history, portfolio charts
        self.show_trans_data0 = Frame(self.main_frame0,bg = clr_var['frm_bg'])
        self.show_trans_data0.pack(side="left",pady=(65,0))

        self.show_trans_data = Frame(self.show_trans_data0,bg=clr_var['frm_bg'], 
                                        highlightbackground=clr_var['frm_bg']) 

        self.show_trans_data.pack()        

        def make_buttons1(frame,texts, commands,row_no):
            """ make buttons which shows on clicking on them the transaction history,
                portfolio history, portfolio charts
                and also button changes the shade ,pop up on  and 
                also shows highlighted border on the right on hover using config_change function
                """
            buttons = Button(frame, text=texts,font=clr_var['fontS11b'],
                             bg=clr_var['wgt_bg'],fg=clr_var['btn_font_fg'],
                             bd=0,width=15,activeforeground=clr_var['btn_font_fg'],
                             activebackground=clr_var['wgt_bg'], relief="sunken",
                             cursor="hand2", command=commands)

            buttons.grid(row=row_no,column=0, ipadx=20, ipady=18)
            
            frame_right = Frame(frame,bg=clr_var['wgt_bg'],width=3)
            frame_right.grid(row=row_no,column=1 )
            # in args mention the other widget(frame_right)  and its options 
            # along with values that you want to change
            # in kwargs the mention the widget(buttons) and its options 
            # along with values as key-value pair that you want to change
            config_change(buttons,frame_right,"bg",clr_var['frm_btn_shd_bg'],clr_var['wgt_bg'], 
                          fg1=clr_var['btn_font_fg1'],fg=clr_var['btn_font_fg'],
                          bg1=clr_var['shd_bg'], bg=clr_var['wgt_bg'], relief1= "flat", relief="sunken")
            return buttons,frame_right



        self.btn1,frm1= make_buttons1(self.show_trans_data,"Transaction History",self.history_table,0)

        self.btn2,frm2 = make_buttons1(self.show_trans_data,"Portfolio ",self.portfolio_table,1)

        self.btn3,frm3 = make_buttons1(self.show_trans_data,"Portfolio charts",self.charts_display,2)
        # update here so that we can get the height of the buttons 
        # in order to config the frame_right heights according to the height of the button
        self.btn3.update()
        # configure the height of the frame_right as per height of buttons
        frm1.config(height=self.btn1.winfo_height())
        frm2.config(height=self.btn2.winfo_height())
        frm3.config(height=self.btn3.winfo_height())
        

        self.profile_frame_window = Frame(self.main_frame0,highlightbackground="blue",highlightthickness=2, bg="orange")

        self.Start_thread = None
        self.Internet_ON = True
        
        # stop_thread is state/signal shared between tkinter main thread and the daemon thread
        # on this state being True it sends the signal to functions in daemon thread to return from the function
        #  because user is quitting,logging out or sold all his shares
        self.stop_thread = False
        
        # dict keeps track of the shares whose latest value cannot be get back from iexcloud api 
        # either due to connection timeout or connection error 
        # dicts has share symbol as key, and exception name as value
        self.Problem_share = {}

        # only start the thread at the start of the app when user has some shares in his portfolio
        # otherwise it will wasteful to create a thread with no share to look the current price for
        if  query_portfolio_all(user_id=self.session_dash['id']): 

            # only start the thread during market hours
            # US market times are 9.30 am to 4pm which translates to 7pm to 1.30pm IST            
            if  check_market_time():

                # create a daemon thread to run in the background the target function continuously
                #  which requests api for the latest share price and calculates the latest_share_value
                # daemon heads close instantly and do not wait for the function to complete, 
                # nondaemonic threads will make sure the function inside is executed till the end
                self.Start_thread =  threading.Thread(target=self.repeat_current_price_of_shares_owned, 
                                                      name="Dashboard Thread", daemon=True) 
                self.Start_thread.start()
            else:
                self.flash_message(message="Market is closed right Now. Market timings 9:30 a.m. to 4 p.m.")
        


    
    def charts_display(self):
        # opens and display portfolio charts
        self.portfolio_charts_window = Table_charts(self.main_frame, "Portfolio Charts",
                                                self.current_price_list_from_thread,
                                                user_id=self.session_dash['id'])        
        self.dashboard_frame.wait_window(self.portfolio_charts_window.portf_charts_window)

    def current_price_of_shares_owned(self):
        """ get the current share_price by routinely looking up the current share price
            of the share owned inside thread"""
        # latest_portfolio_value at the start of the function
        start_value = int(self.latest_portfolio_value)

        # close the thread if the user quits/logs out the window which self.stop_thread to be true
        # before the rest of the function below has  not started executing
        # when user has already exit before the new cycle/iteration of rest of  this function 
        # then return from the function as already latest value from previous cycle is updated 
        # into database and getting new values would would be a waste of time
        if self.stop_thread:
            # returning from the function before executing the rest of the function
            return
        try:
            # query returns the list sorted in descending order by share_owned to match the 
            # treeview list of shares which are also in descending order
            current_portfolio = query_portfolio_all(user_id=self.session_dash['id'])

            # when new user logs in there is no need to run the function
            #  because he wont have any shares in his portfolio to look to get the latest value for
            # also when user sells all his shares then there is no need
            #  to run the fucntion again because there won't be any shares to request api calls for
            # when user has already logged and durring the session he sells 
            # all his shares then stop the thread
            if not current_portfolio:
                # stopping the thread because user sold all his shares    
                self.stop_thread = True
                return

            # list stores the share details and their latest current prices as tuple
            current_price_list_from_thread = []

        # catch server errors in the thread
        except (InterfaceError, OperationalError,IntegrityError, Warning) as e:  
            # stop the thread if there is server issue querying portfolio details from the server
            self.stop_thread = True

            return False

        def lookup_shares_latest(share_list):
            """ the producer function that gets the share prices from the iexcloud api"""
            if share_list[1] in self.Problem_share:
                # store the problem shares in a dictionary with problem share symbol as key 
                # and its exception name/ full exceptoin as value
                # replace the problem shares share value with last/previously stored latest share value either
                # from the database or storing the last saved value of the problem latestshare value               
                return share_list[0],share_list[4],share_list[5]
            try:
                current_price = round_format(float(lookup_latest(share_list[1])['price']))
            except requests.exceptions.ConnectionError as e:
                return

            # when api takes longer to respond or api responses with error codes
            #  then catch the exception and send the values from the database
            except (requests.exceptions.HTTPError,requests.exceptions.Timeout,requests.RequestException) as e:
                # add the problem share to the dictionary with share symbol as key and error and exception as value
                # error is wrong symbol which throws httperror, timeout error,requestexception error
                self.Problem_share[share_list[1]] = (e.__class__.__name__, f"wrong symbol {share_list[1]}")
                # when problem share found then just send the values of current_portfolio from the database
                return share_list[0],share_list[4],share_list[5]
            except TypeError as e:
                # when user stock in the portfolio is delisted from the market 
                # the api sends None value from share price which throws typerror
                self.Problem_share[share_list[1]] = (e.__class__.__name__, f"delisted share {share_list[1]}")
                # when problem share found then just send the values of current_portfolio from the database
                return share_list[0],share_list[4],share_list[5]
            else:
                # only set the current value when there are no exception found above
                current_value = current_price * share_list[3] 
            
            # since threading sequence between multiple threads changes anytime 
            # due to pre-emptive multitaasking when the function is running
            # due to which we are not able to control the order of data 
            # that we want to append to the current price list so return the values
            # we get from api to append in the current price list in the result for loop below
            #  where order of the data is as per the iterable sequence as executor.map returns the results 
            # in order of the iterables ie current portfolio which is what we want to append to current price list
            return share_list[0],current_price,current_value


        # normally a loop takes 7-8 seconds for getting the values for 6 shares 
        # and makes the app wait as it a sequential process
        # MULTITHREADING Takes on avg 1-2.5 seconds for getting the values for 6 shares
        #  and does not make the app wait as it is concurrent process
        # making threadpool to fetch the share prices using multiple thread
        #  to retrieve the prices of multiple share in the same time
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            # set the timeout to 10 seconds to limit the time to fetch the results from the threads 
            # after timeout time execute the below codes , this helps to avoid fatal python error
            #  when quitting the app and does not make the app to wait long if threadpool threads are running slow
            results = executor.map(lookup_shares_latest,current_portfolio, timeout=10)

            # set the bool in order to indicate that executor threads are working inside the daemon thread
            self.threadpool_execution = True

            # executor.map returns the values in the order of the iterable(current_portfolio)  
            # we can loop over the values and append them to list and also catch if there is any exceptions
            # the consumer function:
            for result in results:

                # display error message when there is no internet connection and
                #  also display error message when all the shares become problem shares 
                # and  throw Timeout error that also means no internet connection
                # so stop the thread, and shutdown executor
                # when internet connection is off during the app session 
                # some threads produce results and some who fails in connection error returns none
                # so check the condition for None to shutdown executor and daemon thread and return
                if result is None or (len(self.Problem_share)==len(current_portfolio)):
                    
                    # the faster way to shut down the threads during off internet connection
                    #  is to return None from the threads when there is connection error 
                    #  or track stored problem_share with connection timeout issues in the dictionary
                    # that None and problem shares are caught in the condition above which then shutsdown the threadpool 
                    # where wait-false means return from the threads immediately without waiting for them to finish and 
                    # cancel_futures cancels all the pending not started yet threads to cancel
                    executor.shutdown(wait=False, cancel_futures=True)

                    # set the bool to false so that application can quit instantly without
                    #  joining the threads and also not asking for confirmation to exit
                    self.threadpool_execution = False

                    # send the signal to stop the thread here because map
                    # in threadpool all the functions inside threads run till completion or error 
                    # so putting and checking for stop_thread signal won't be of use there anyway
                    # stop_thread signal here in the results is a faster way to to close the threads
                    #  because result returns the result values of the functions in the threadpool threads
                    # the above condition checks for none result or problem shares
                    # if any of the function returns None the condition will be true and
                    #  then executor will shutdown the threadpool threads
                    # stop_thread signal will then make this current_price function to return in the below condition
                    # this way executor threads will be first shutdown 
                    # then daemon thread will be shut down later and app wont have to 
                    # wait for threadpool threads to finish their execution as they are already shutdown above
                    self.stop_thread= True

                    # set the bool to false so that when internet connection is off
                    # so when user quits the app, app won't ask for confirmation to exit before quitting
                    self.Internet_ON = False
                    
                    # display  the error window when connection is off
                    self.error_display(message="Connection Timed Out. Please check your Internet connection")
                    return

                
                # post transaction the current price values from the function are irrelevant to update 
                # and when user exits/logs out which means stop_thread is true,
                #  app  will  exit asap and won't
                #  update the database with values from the thread's current prices
                # because app would have already updated databasae with new/latest values in the transaction itself so check for transactino not done
                # this will only work when threadpool threads are under execution 
                # and user has done a transaction and exiting post transaction
                if self.stop_thread and not self.transaction_not_done:
                    
                    # shutdown executor in order to stop the fatal python error from happening
                    #  when threadpool_executor is running
                    # wait False will return immediatelly from  all running threads before completion
                    #  and cancel_futures will cancel all the pending threads which has not been started yet
                    executor.shutdown(wait=False, cancel_futures=True)
                    
                    return
                # append the result from the target/producer function into current price list as tuple 
                current_price_list_from_thread.append(result)
                    

        # now we are back to the daemon thread so set the execution_thread bool to False 
        self.threadpool_execution = False

        index ,current_price, current_value, = zip(*current_price_list_from_thread)

        # calculate the total sum of value of share_owned in order to get current portfolio value
        latest_share_value=0
        for val in current_value:
            latest_share_value += round_format(val)

        # latest_portfolio_value at the end of the function
        end_value = int(self.latest_portfolio_value)
        
        # since latest_portfolio_value is non-local to the function and also used in actual_transaction function
        # so check the latest portfolio value at the start of the function and at the end 
        # of the function if the portfolio value doesn't change that means 
        # no transaction took place during the running function in this concurrent thread
        # if any transaction happens which will change the nonlocallatest portfolio value 
        # so end value will not match with start value so don't change the dashboard highglights
        # only change the dashboard highlights value when start and end value match
        #  and then set the latest portfolio value to the new value inside the condition
        #  for next loop/iteration of thread where this value will become the start value
        if start_value == end_value:

            # return from the function in the thread before updatign the below values from the threads 
            # when user has logged out/quit the application post transaction 
            # which had set the stop_thread to true, so updating the values is not needed 
            # when user has already quit the app
            # but the thread function has somehow bypassed the above condition due to faster speed or 
            # race conditions with user quitting and thread bypassing the if condition above
            # although it will be rare edge case so check if user has quit/logged out or not 
            # before finally updating the  below values  which 
            # are also then used in other functions so make sure right values from
            #  thread or transaction goes everywhere,
            # and also updating the dashboard highlights with values from the thread 
            # only during the session of the app and not when user has quit the app already
            if self.stop_thread:
                return
            
            # set the update price list to according to the new values generated by the function in the thread
            # these values are use to update the database when user logs out or closes the app 
            # so that in the database the latest closing values are stored 
            # and those latest closing values are then showed to the user when the user logs in next time
            # list is sorted in ascending order on the basis of share_id by default 
            # which is required to update the database on the basis of share_id only
            self.update_price_list_on_exit = sorted(current_price_list_from_thread)

            # only pass the values and list of latest prices when there is no transaction going on
            # in order to update the charts and portfolio table  with latest data 
            # and also to update the database on user logout or quitting,
            # only when there is no transaction going on
            # when transaction happens the values in this function will be older values 
            # which we don't want to pass especially immediately after transaction 
            # those tables and charts will use database values post-transaction to show the latest values there

            # this bool indicate any transaction didn't happen in other tkinter main thread
            #  during the run of this function in the concurrent daemon thread
            # so when user logs out or quits the app the update the database from values from the thread
            self.transaction_not_done = True


            # these values are passed to logout and quit function to save the
            #  latest value of the portfolio to update in the database
            self.latest_share_value = round_format(latest_share_value)
            self.latest_portfolio_value = self.latest_share_value

            
            # Memoization 
            #  current_price_list_from_thread gets appended/updated
            #  in the background by the function and store final list of the 
            # current_price_list_from_thread into different variable
            # as the different variable is accessed in different parts of the program,
            #  the different parts/functions will always have a value to work with even though 
            # in the background the current_price_list_from_thread is getting updated
            # ie caching which makes the program faster and responsive and isolates/separates
            #  expensive operation like current_price_list_from_thread with other functional operation in the program
            
            # assign the current_price list to self.current_price in order to store the final list values
            # if we directly append to self.current_price list then we won't 
            # be able to use the self.current_price_list_from_thread in portfolio table and portfolio charts
            # till the list has fully appended so do the append operation on different list
            #  and assign the final list values to self current list
            self.current_price_list_from_thread =  current_price_list_from_thread

            # passing the latest current prices and values in the portfolio table 
            # only when portfolio table is opened 
            # so this thread supplies/produces/write the latest data and continuous loop 
            # running in the function is using .after method 
            # in the portfolio table that reads/gets the data and set the treeview rows valuess accordingly  
            if hasattr(self,"portfolio_tables") and self.portfolio_tables:
                self.portfolio_tables.current_price_list_from_thread = current_price_list_from_thread

            # update dashboard highlights with latest share values from the thread
            self.change_highlights_text(self.latest_portf_value,user_id=self.session_dash['id'],
                                        update_value=self.latest_share_value)
            self.change_highlights_text(self.invested_value,user_id=self.session_dash['id'])




    def repeat_current_price_of_shares_owned(self):

        # run continuous loop in the daemon thread
        while True: 
            self.current_price_of_shares_owned()
            # self.stop_thread being true sends the signal that user has logged and 
            # break the loop and stop running
            # this bool state makes sures that the function returns/breaks 
            # as soon as user logs out/quits because the self.stop_thread values is 
            # set to true in the logout function or quit functions
            # as  the share data is fetched through api using the above current_price function
            # and that function is already in the while loop in the repeat_current_price function 
            # which is the target function of threading
            # so even if the user logs out/quits the since this function is already in the execution 
            # it will run continuously despite user logging out/quitting
            # so self.stop_thread gives the signal that user has logged out and stop running and return
            # we need this condition to stop the current function and loop 
            # other wise it will throw key error becuase ['id'] has been set none on logout
            # in order to avoid key error we need to return from the current_price function 
            # through the conditions inside it and then break the loop in the repeat_current_price function 
            if self.stop_thread:
                # during stopping the while loop and closing the thread
                #  remove the pointer to the thread  this is helpful to quit the window instantly especially after log out
                #  without asking for confirmation and also without joining the thread during quitting because function inside 
                # the thread have already returned so no need to wait for threads function to finish their task anymore
                # when user has sold all his shares which also stop the thread and set the pointer to None here
                # so when user again makes any purchase after selling all
                #  his shares then  a new thread can be started in change_highlights_text function which is executed post-transaction 
                self.Start_thread = None
                # set the stop_thread to false so that when next time thread is started again 
                #  from change_highlights_text function when user purchases a new share
                # stop_thread being false won't make the  target functions inside thread to return immediately
                self.stop_thread = False
                return

            # retrieve the share prices from the api with a gap of 5 seconds between each retrieval
            # make the thread dormant/sleeping and running in the background without consuming CPU power for 5 secons
            time.sleep(5)

    def history_table(self):
        """ display transaction history table"""
        history_table = Table_data(self.main_frame, "Transaction History",
                                    height=10,user_id=self.session_dash['id'])
        self.dashboard_frame.wait_window(history_table.trans_history_modal)

    def portfolio_table(self):
        """ display portfolio table with current values for each share"""
        self.portfolio_tables = Table_data(self.main_frame, "Portfolio",
                                            self.current_price_list_from_thread,height=5, 
                                            user_id=self.session_dash['id'])
        self.dashboard_frame.wait_window(self.portfolio_tables.trans_history_modal)



    def Footer_frame(self):

        # footer frame 
        self.footer_frame = Frame(self.dashboard_frame,  background=clr_var['wgt_bg'],relief='flat',bd=1)
        self.footer_frame.pack( fill="x", side='bottom')

        # frame for text in footer 
        copyright = u"\u00A9" # code for copyright symbol
        self.footer_label_frame = Frame(self.footer_frame, background=clr_var['wgt_bg'])
        self.footer_label_frame.pack( expand=True)

        def text_tag(frame,*args,change=False,**kwargs):
            """creates text widget, configures and adds tags to the text, insert text """
            widget = Text(frame, height=1,font=clr_var['fontS8'], fg=clr_var['btn_font_fg'],
                            relief='flat', cursor="arrow", bg=clr_var['wgt_bg'])
            widget.tag_configure("bold", font=clr_var['fontS8b'])
            widget.tag_configure("justfy", justify="center")
            # make "IEX" a hyperlink
            if "IEX" in args:
                # we can overwrite the configuration and also tag inherits the configurations from the above
                widget.tag_configure("bold", foreground=clr_var['btn_shd_bg'], underline=True)
                def open_link(event):
                    webbrowser.open_new(r"https://iexcloud.io/")
                def show_hand_cursor(event):
                    widget.config(cursor="hand2")
                def hide_hand_cursor(event):
                    widget.config(cursor='')
                widget.tag_bind("bold","<Button-1>",open_link)
                widget.tag_bind("bold","<Enter>",show_hand_cursor)
                widget.tag_bind("bold","<Leave>",hide_hand_cursor)

            # insert text in the args sequentially
            for arg in args:
                widget.insert("end",arg)

            # only bold when change is True
            # through this algorithm any number of words/sentence/character in any order can be made bold
            if change:
                if len(args)>1:
                    if kwargs:
                        counter = 0
                        for i in range(len(args)):
                            for key in kwargs.keys():
                                # check if i matches the value of kwargs[key]
                                # ex if bold_arg_index = 1 -> kwargs[bold_arg_index] = 1,check if i == 1
                                # ex if bold_arg_index = 4 -> kwargs[bold_arg_index] = 4,check if i == 4
                                # this condition is useful when multiple kwargs and args are given
                                if i == kwargs[key]:
                                    # add the bold tag starting from 1.counter ie. counter value upto
                                    # counter value + length of the word mentioned as the index in kwargs
                                    # if kwargs mention bold =1 kwargs[key] is bold and its value is 1,
                                    # so args[kwargs[key]] means bold the first args item 
                                    # the item being a letter,word,sentence
                                    widget.tag_add("bold",f"1.{counter}",f"1.{counter + len(args[kwargs[key]]) }")

                            # add the length of the word/sentence/character in args[i] to the counter
                            # ex if args[0] has "Z" in args then counter will add len(Z) to it ie counter += 1 = 1
                            # ex if args[1] has "Z12" in args then counter will add len(Z12) to it ie counter += 2 = 4
                            counter += len(args[i])
                            i +=1


                else:
                    # it either bolds the first word or if only one word
                    #  then bolds everything till the end because len(args[0]) will be "end"
                    #  because args[0] will be the word itself so it will get bold till the end
                    widget.tag_add("bold","1.0",f"1.{len(args[0])}")

            widget.tag_add("justfy","1.0","end")
            # remove the cursor from the text on clicking the link
            widget.config(state='disabled')
            widget.pack()
            return widget

        self.footer_label = text_tag(self.footer_label_frame,"Designed by ",
                                     "Arsalan Shaikh",change=True,bold_arg_index=1)
        self.footer_label1 = text_tag(self.footer_label_frame,
                                      f"{copyright}Copyright Arsalan Shaikh. All Rights Reserved")
        self.footer_label2 = text_tag(self.footer_label_frame,"Data provided by ", "IEX",
                                      change=True,bold_arg_index=1)

    def error_display(self, message="Error!"):
        """ displays error window during major errors like no internet connection"""
        def pack_error_frame(*args):
            self.error_frame_window.destroy()
            
            # since we are using update the tkinter will map/pack the frames before 
            # since we are using update on multiple frames sequentially multiple frames will map before sequentially
            # this will avoid the recalculation of any widgets because widget are
            #  being mapped in their positions already before using update
            # this makes  transition/refresh smoother but frames packing little slower than ideal 
            # although it is not so noticeable and but it avoids flashing screen on frame packing
            #  which is because tkinter has to do lot of calculation and recalculation
            # of the positions of the frame and widgets inside the frames
            self.header_frame.update()
            self.header_frame.pack(fill="x")

            self.main_frame0.update()
            self.main_frame0.pack(fill="both")

            self.show_trans_data0.update()

            self.main_frame.pack(side="left",padx=(10,5))
            self.show_trans_data0.pack(side="left",pady=(65,0))

            # since main frame is loaded then switch the command of profile btn 
            # to execute the change profile when clicked again
            self.Profile_btn['command'] = self.change_profile
            # change the tooltip text for profile and logo button
            self.toollogo.text = "Welcome"
            self.toolprofile.text = "Check Profile"

        #pack_forget works here because main_frame is already created and we can hide it from the screen
        # and pack destroy and recreate seem to bring blank screen
        self.header_frame.pack_forget()
        self.main_frame0.pack_forget()
        self.main_frame.pack_forget()
        self.show_trans_data0.pack_forget()

        # recreate the error_frame window so that the all the children's positions are maintained
        # since the error_frame window is not created till this line and 
        # the error_frame window is created in the below lines
        # with pack_forget there seem to some miscalculations when pack is restored
        #  which changes the alignment of the children's positions
        # so better destroy and recreate the frame which does not consume much memory and not causes memory leak
        # it is better to maintain this way
        # we can destroy the error_frame window and recreate because this 
        # function literally creates the error_frame window
        # in this function we create all the error_frame window's frame and its 
        # children so all the alignment of the widgets are intact
        self.error_frame_window = Frame(self.dashboard_frame,bg=clr_var['frm_bg'])
        self.error_frame_window.pack(fill="both", expand=True,)

        self.logo.bind("<Button-1>", pack_error_frame)
        # change the command of profile button to display main frame when clicked again
        self.Profile_btn['command'] = pack_error_frame
        # change the text for the tooltip for profil button and logo button
        self.toollogo.text = "Back to Dashboard"
        self.toolprofile.text = "Back to Dashboard"


        self.error_window = Frame(self.error_frame_window, bg=clr_var['frm_bg'])
        self.error_window.pack(expand=True)

        self.error_img_frm = Frame(self.error_window, bg=clr_var['wgt_bg'],width=320,height=250)
        self.error_img_frm.pack(side="left")
        self.error_img_frm.pack_propagate(0)

        self.error_image_label = Label(self.error_img_frm,anchor="center", border=0,bg=clr_var['wgt_bg'])
        self.error_image_label.pack(expand=True)
        image_widget(self.error_image_label,"images/system.png",(250,200), 
                     color=clr_var['wgt_bg'], no_colour=True)

        self.error_frame = Frame(self.error_window,width=320,height=250,
                                 bg=clr_var['wgt_bg'])
        self.error_frame.pack(side="left", pady=10)
        self.error_frame.pack_propagate(0)



        self.error_title_frame = Frame(self.error_frame,  bg=clr_var['wgt_bg'] )
        self.error_title_frame.pack(expand=True)

        self.error_title = Label(self.error_title_frame,text=message,font=clr_var['fontS14'],
                                    bg=clr_var['wgt_bg'], fg=clr_var['ttl_fg'],wraplength=250,)
        self.error_title.grid(row=0,  column=0,pady=(10,0))
        back_btn = make_button_dark(self.error_title_frame,"Back",pack_error_frame)
        back_btn.grid(row=1,column=0, pady=10)

    def __repr__(self) :
        return f"Dashboard_window {self.dashboard_frame} "
