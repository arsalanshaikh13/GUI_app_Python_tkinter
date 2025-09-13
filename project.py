#! /usr/bin/env python
import time
start = time.perf_counter()

import re
import os
import inspect
import helpers
import platform

from tkinter import Tk,BooleanVar, Checkbutton, StringVar, Label, Button, Frame,PhotoImage, messagebox
from helpers import (User, clr_var, clr_var,clr_var_dark,clr_var_light,
                     image_widget, make_button_dark,make_entry)
from window import ToolTip
from models import  query_user, query_user_login, insert_user
from functools import partial
from sqlite3 import InterfaceError, OperationalError, IntegrityError
from dashboard import Dashboard_window

# change the helpers-module variable   as per the color mode in environment variable on opening the app
# in order to affect all the color variables in all other modules where helpers module is imported
if os.environ['COLOUR_MODE'] == "dark_mode":
    helpers.clr_var = clr_var_dark
else:
    helpers.clr_var = clr_var_light
clr_var = helpers.clr_var


# App class for the app App
class AppWindow:

    def __init__(self,root=None, title=None,geometry=None):
        """initializing the AppWindow attributes"""
        self.root = root
        self.root.title(title)
        self.root.geometry(geometry)
        self.root.configure(bg=clr_var['wgt_bg'])

        #  windows support .ico format
        if platform.system() == "Windows":
            self.root.iconbitmap(default="images/stock_logo11.ico")
        # Linux systems do not support ico format
        # so instead show photoimage on the icon
        elif platform.system() in ["Linux","macOS"]:
            icon_image = PhotoImage(file="images/stock_logo11.png")
            self.root.tk.call('wm', 'iconphoto', self.root._w,"-default", icon_image)
        # not allowing AppWindow to expand  
        self.root.resizable(0,0) 
        # not allowing AppWindow to shrink
        self.root.minsize(800,500) 
                
        # open the login window by default
        self.Login = Login_form(self.root, os.environ['COLOUR_MODE']) 

    
class Common_attributes_and_methods:
    def __init__(self, mster):

        self.mster = mster
        #open show and hide image and resize and return photoimage to be used in show and hide button
        self.show_image = image_widget(None,"images/eye.png",(20,18))
        self.hide_image = image_widget(None,"images/hidden.png",(20,18))


        # list that tracks the state of regex validation
        self.regex_validation = ["Email", "Password"]

        # empty variable to use for  display label in order hide/show the label in registration/login form
        # display_label is overwritten in registration_form and login_form with tkinter label
        # that tkinter label is then referred in the methods below and not the string
        self.display_label = ""

        # variable bool to store the enable submit btn bool
        self.enable_button = False
        # track after id of .after callbacks for removing the display label for errors
        #  to prevent clashing of multiple after callbacks
        self.after_id = None

    def show(self, key, frame):
        """  show function  shows the password in the entry
            and replaces the show button with hide button  """
        buttons = Button(frame, command=lambda k=key, frame=frame:self.hide(k, frame),cursor="hand2",
                        image=self.hide_image, relief="flat", activebackground=clr_var['wgt_bg'], background=clr_var['wgt_bg'],bd=0)

        if key == "Confirm password btn":
            self.conf_psswd_entry.config(show="")
            if self.hide_button1:
                self.hide_button1.destroy()

            self.hide_button1 = buttons
            self.hide_button1.grid(row=0,column=1)
            self.conf_ttip = ToolTip(self.hide_button1, text = "Hide Password")

        else:
            # self.hide_button is used in login and registration window which are 
            # in separate classes so we can use same variables
            self.psswd_entry.config(show="")
            if self.hide_button:
                self.hide_button.destroy()

            self.hide_button = buttons
            self.hide_button.grid(row=0,column=1)
            self.pass_ttip = ToolTip(self.hide_button, text = "Hide Password")


    def hide(self, key, frame):
        """  hide function hides the password in the entry
            and replaces the hide button with show button """
        buttons = Button(frame, command=lambda k=key, frame=frame:self.show(k, frame),cursor="hand2",
                        image=self.show_image, relief="flat", activebackground=clr_var['wgt_bg'], background=clr_var['wgt_bg'],bd=0)


        if key == "Confirm password btn":
            self.conf_psswd_entry.config(show="*")
            if self.show_button1:
                self.show_button1.destroy()

            self.show_button1 = buttons
            self.show_button1.grid(row=0,column=1)
            self.conf_ttip = ToolTip(self.show_button1, text = "Show Password")

        else:
            # self.show_button is used in login and registration window which are in
            #  separate classes so we can use same variables
            self.psswd_entry.config(show="*")
            if self.show_button:
                self.show_button.destroy()

            self.show_button = buttons
            self.show_button.grid(row=0,column=1)
            self.pass_ttip = ToolTip(self.show_button, text = "Show Password")

    def display_label_widget(self,disp_label,frame, text=None, width=0, bg=None, fg="", row=0, columnspan=0):
        """ reconfigure the label to show the error message at the bottom when there is error in particular field entry
            in login/registration window"""

        if self.after_id :
            disp_label.after_cancel(self.after_id)
            self.after_id = None

        disp_label.config( text=text,width=width, bg=fg, fg=bg ,font=('Microsoft Yahei UI Light',8,"bold"))
        disp_label.grid(row=row, columnspan=columnspan)

        # cancel previous after callbacks and set after id to none
        # track after id of .after callbacks to prevent clashing of multiple after callbacks
        self.after_id = disp_label.after(2000,disp_label.grid_forget)


    # enable submit btn on key pressed in password button
    def enable_submit_btn(self,event):
        """ when keys are entered in the password entry
            the condition checks if all the entries are not empty
            and then the submit button is enabled """

        # enable_submit_btn is used in login and registration form so the attributes of both the 
        # classes are used here
        try:
            # for registration_form object "self" the below logic applies
            if self.usrnm.get() != "Username" and self.email.get() != "Email" and self.passwrd.get() != "Password"  and self.conf_passwrd.get() != "Confirm Password":
                # check if regex_validation is empty
                if not self.regex_validation :

                    if self.passwrd.get() == self.conf_passwrd.get():
                        self.display_label_widget(self.display_label, self.registration_frame, "Passwords match",30,"green",clr_var['wgt_bg'], 8, 2)
                        self.submit_btn['state'] = 'normal'
                        self.enable_button = True
                        return self.enable_button
                    else:
                        self.submit_btn['state'] = "disabled"
                        self.display_label_widget(self.display_label, self.registration_frame, "Passwords dont match",30,"red",clr_var['wgt_bg'], 8, 2)

                elif  "Email" in self.regex_validation:
                    self.submit_btn['state'] = "disabled"
                    self.display_label_widget(self.display_label, self.registration_frame, "Can't proceed check email",30,"red",clr_var['wgt_bg'], 8, 2)

                elif "Password" in self.regex_validation:
                    self.submit_btn['state'] = "disabled"
                    self.display_label_widget(self.display_label, self.registration_frame, "Can't proceed check password",30,"red",clr_var['wgt_bg'], 8, 2)
            else:
                self.submit_btn['state'] = "disabled"
                self.display_label_widget(self.display_label, self.registration_frame, "Can't proceed fields are empty",
                                          30,"brown",clr_var['wgt_bg'], 8, 2)

        except AttributeError as e:
            # since self.usrnm.log is in login frame and  not in the registration frame app will raise attribute error
            # for Login_form object "self" the below logic applies
            if not self.regex_validation and self.usrnm_log.get() != "Username"  and self.passwrd.get() != "Password" :
                self.submit_btn['state'] = 'normal'
                self.enable_button = True
                return self.enable_button
            else:
                self.submit_btn['state'] = "disabled"

        self.enable_button = False
        return self.enable_button

    def regex_password(self,event, frame, row, columnspan):
        """ checks the password in entry fields matching regex pattern """
        # assign the full pathname of the widget to variable
        key_release_widget = event.widget._w

        #check if email is in the pathname of the widget
        if  "email" in key_release_widget :

            pattern_text = self.email.get()
            reg_regular_expression = str(r"^[\w\.-]+@([\w-]+\.)+[\w-]{2,4}$")
            label_text = {"match":"Email matches requirements","not_match": "Email does not match requirements"}


        # check if password is in the pathname of the widget
        elif "password" in key_release_widget :

            pattern_text = self.passwrd.get()
            reg_regular_expression = str(r"^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[@$!%*#?&])[A-Za-z\d@$!#%*?&]{8,20}$")
            label_text = {"match":"Password matches requirements","not_match":"Password does not match requirements"}
            # since we only need to match password with regex in login_form
            # so reassign the regex_validation to a list containing 1 item password only
            if 'login_frame' in key_release_widget:
                self.regex_validation = ['Password']

        pat_pattern = re.compile(reg_regular_expression)
        pat_match = pat_pattern.findall(pattern_text)

        #validating conditions
        if pat_match:
            # display the pattern match message in green
            self.display_label_widget(self.display_label, frame, label_text["match"],
                                        30,"green",clr_var['wgt_bg'], row, columnspan)
            # remove the items from regex_validation when pattern match
            if "Email" in self.regex_validation and "Email" in label_text['match']:
                self.regex_validation.remove("Email")
            elif "Password" in self.regex_validation and "Password" in label_text['match'] :
                self.regex_validation.remove('Password')

        else:
            # display pattern not match message
            self.display_label_widget(self.display_label, frame, label_text["not_match"],
                                        30,"red",clr_var['wgt_bg'], row, columnspan)


    def hide_password(self, event, entry):
        """hide the password and set binding methods of validation of password and enabling submit button """

        #clear the default "enter password" from the entry
        entry.delete(0,"end")
        # set the entry option to show "*" in order to hide the password entered by user
        entry.config(show="*")

        # assign the event widget pathname to check in the condition below
        event_widget = event.widget._w
        # make sure function is executed in login frame
        if "login_frame" in event_widget:
            entry.bind("<KeyRelease>", self.validatePassword )
            entry.bind("<KeyRelease>",self.enable_submit_btn, add="+")
        # function working in registration frame
        else:
            entry.bind("<KeyRelease>", self.enable_submit_btn)


class Registration_form(Common_attributes_and_methods):
    """class for all the widgets for the registration form frame"""
    def __init__(self, mster, mode ):
        super().__init__(mster)
        """setup the widgets of the registration frame """
        # base the color of the variables on the basis of the color set in helpers.clr_var
        # use the clr_var dictionary containing color variables keys and values on the basis of the color mode
        # color mode is either default set on the app window, or user changes the color mode in the app
        global clr_var
        clr_var = helpers.clr_var

        self.mster = mster
        self.mode = mode

        # cover the entire root window with the frame
        self.reg_full_window = Frame (self.mster,name="reg_full_window", bg=clr_var['frm_bg'])
        self.reg_full_window.pack(fill="both", expand=True)

        # the base frame in which the photo and entry fields will be set
        self.registration_window = Frame(self.reg_full_window, bg=clr_var['wgt_bg'])
        self.registration_window.pack( expand=True)

        # setup the image on the registration window
        self.label_image = Label(self.registration_window,anchor="center", border=0,bg=clr_var['wgt_bg'])
        self.label_image.pack(side="left",pady=(0,25))
        # function that opens and resizes and colors the background of the image and adds to the label widget
        image_widget(self.label_image,"images/8432_freepik.jpg",(400,300), color=clr_var['wgt_bg'])


        # create a registration Frame
        self.registration_frame = Frame(self.registration_window,name="registration_frame",
                                        width=320,height=350, bg=clr_var['wgt_bg'])
        self.registration_frame.pack(side="left")
        self.registration_frame.grid_propagate(0)


        self.Registration_title = Label(self.registration_frame, text="Sign Up", bg=clr_var['wgt_bg'], fg=clr_var['btn_bg'],
                                  font=clr_var['fontM14']).grid(row=0,columnspan=2, padx=10,pady=(10,0))
        # create StringVar to get and set the values of username, email, password from entries
        self.usrnm = StringVar()
        self.email = StringVar()
        self.passwrd = StringVar()
        self.conf_passwrd = StringVar()

        # Username entry frame
        self.usrnm_entry_frame = Frame(self.registration_frame,bg=clr_var['wgt_bg'])
        self.usrnm_entry_frame.grid(row=1, column=0,columnspan=2,padx=20,pady=10,sticky="w")

        # function to create entry with default text  highlighted line at the bottom
        self.usrnm_entry = make_entry(self.usrnm_entry_frame,self.usrnm,"Username",font=clr_var['fontM11'])
        self.usrnm_entry.bind("<KeyRelease>", self.enable_submit_btn)

        # email entry frame
        self.eml_entry_frame = Frame(self.registration_frame,bg=clr_var['wgt_bg'])
        self.eml_entry_frame.grid(row=2, column=0,columnspan=2,padx=20,pady=10,sticky="w")

        # function that creates email entry with default text and frame dark border at the bottom
        self.eml_entry = make_entry(self.eml_entry_frame,self.email,"Email",name="email",font=clr_var['fontM11'])

        # using the partials assemble/group the different arguments together in one function reference for checking regex pattern of the password
        self.validatePassword = partial(self.regex_password, frame=self.registration_frame, row=8, columnspan=2)
        self.eml_entry.bind("<KeyRelease>", self.enable_submit_btn)
        self.eml_entry.bind("<KeyRelease>", self.validatePassword, add="+")

        # password entry frame
        self.psswd_entry_frame = Frame(self.registration_frame,bg=clr_var['wgt_bg'])
        self.psswd_entry_frame.grid(row=3, column=0,columnspan=2,padx=20,pady=10,sticky="w")

        # function that creates password entry with default text and frame dark border at the bottom
        self.psswd_entry, self.show_button = make_entry(self.psswd_entry_frame,self.passwrd,"Password",
                                                        func=lambda t="Button1 clicked",frame=self.psswd_entry_frame: self.show(t, frame),
                                                        image=self.show_image,font=clr_var['fontM11'],
                                                        width=22,name="password")
        self.pass_ttip = ToolTip(self.show_button, text = "Show Password")


        # the criteria for password pattern to that is allowed for user
        text = inspect.cleandoc(f"""Password requirements:
                    Has minimum 8 characters in length.
                    At least one uppercase English letter.
                    At least one lowercase English letter.
                    At least one digit.
                    At least one special character.""")

        tooltip_pass = ToolTip(self.psswd_entry, text=text)


        self.validatePassword = partial(self.regex_password, frame=self.registration_frame, row=8, columnspan=2)
        self.psswd_entry.bind("<KeyRelease>", self.validatePassword)


        # confirm password entry frame and the entry field
        self.conf_psswd_entry_frame = Frame(self.registration_frame,bg=clr_var['wgt_bg'])
        self.conf_psswd_entry_frame.grid(row=4, column=0,columnspan=2,padx=20,pady=10,sticky="w")

        self.conf_psswd_entry,self.show_button1 = make_entry(self.conf_psswd_entry_frame,self.conf_passwrd,"Confirm Password",
                                                             func=lambda t="Confirm password btn",frame=self.conf_psswd_entry_frame: self.show(t,frame),
                                                             image=self.show_image,font=clr_var['fontM11'],width=22,name="confirm_password")
        self.conf_ttip = ToolTip(self.show_button1, text = "Show Password")

        self.conf_psswd_entry.bind("<FocusIn>", lambda event, entry=self.conf_psswd_entry: self.hide_password(event, entry))
        self.conf_psswd_entry.bind("<Return>", self.save_info )

        # variables to use in the self.show function
        self.hide_button1 = ""
        self.hide_button = ""


        # create a Checkbox for show or hide password
        self.terms=BooleanVar()
        self.terms_conditions = Checkbutton(self.registration_frame,text="Accept terms and conditions. ",var=self.terms,
                                            cursor="hand2", relief="flat",bg=clr_var['wgt_bg'],fg=clr_var['btn_font_fg'],
                                            font=clr_var['fontM8b'],activebackground=clr_var['wgt_bg'],
                                            activeforeground=clr_var['btn_font_fg'],
                                            selectcolor=clr_var['wgt_bg'])
        self.terms_conditions.grid(row=5, column=0, columnspan=2, padx=20, pady=2,  sticky="w")

        # create a submit button with decorations and responsive hover
        self.submit_btn = make_button_dark(self.registration_frame,"Submit",func=self.save_info,
                                            state="disabled", width=20,font=clr_var['fontM10b']) 
        self.submit_btn.grid(row=6, column=0,columnspan=2,padx=25,pady=5, sticky="w")

        self.log_frame = BooleanVar()
        self.log_label = Label(self.registration_frame, text="Already Registered?",
                                      fg=clr_var['btn_font_fg'],bg=clr_var['wgt_bg'], font=clr_var['fontM9'])
        self.log_label.grid(row=7,column=0,sticky="e")

        # Change frame to Login Button
        self.login_frame_btn = Checkbutton(self.registration_frame, text="Login",var=self.log_frame,
                                            indicatoron=False,cursor="hand2", font=clr_var['fontM9'],
                                            fg=clr_var['btn_bg'],bg=clr_var['wgt_bg'],activeforeground=clr_var['btn_bg'],
                                            activebackground=clr_var['wgt_bg'],highlightbackground=clr_var['wgt_bg'],
                                           relief="flat",overrelief="flat", offrelief="flat", command=self.change_to_Login_frame)
        self.login_frame_btn.grid(row=7, column=1, sticky="w")

        # display label to show the errors at the bottom of registration frame,
        # create the label here in order to use it again and again
        # rather than destroying and making the label again to avoid memory leak and faster showing up of error labels
        self.display_label = Label(self.registration_frame, text="",width=30 ,wraplength=150)

    def check_entry_info(self,user, key, value, frame):
        """check user details in the database for any user
            to prevent duplication and only allow unique entries
            if duplicate found then show the error message"""

        # check the user details  in database
        user_query = query_user(key, value)

        # when user_query is empty then return because user has entered unique entries
        if not user_query:
            return True

        if user.username in user_query:
            self.display_label_widget(self.display_label, frame, "Username already taken",30,"brown",clr_var['wgt_bg'], 8, 2)
            self.submit_btn['state'] = "disabled"

        elif user.email in user_query:
            self.display_label_widget(self.display_label, frame, "Email already taken.",30,"brown",clr_var['wgt_bg'], 8, 2)
            self.submit_btn['state'] = "disabled"

        elif user.password in user_query:
            self.display_label_widget(self.display_label, frame, "please enter unique password",30,"brown",clr_var['wgt_bg'], 8, 2)
            self.submit_btn['state'] = "disabled"

        return False

    # Function to save the input by the user in the GUI form
    def save_info(self,*args): 
        """ check for user details in for unique entries into app, insert the user details in database
            destroy registration window and open login window"""

        # set the focus on window in order to avoid highlighting any widget  on window reload or error label
        # also this helps in avoiding hide_password function to be executed automatically and
        # hide_password will only work when user specifically goes/focuses in to the widget for entry
        self.registration_window.focus_set()
        if not self.terms.get():
            self.display_label_widget(self.display_label, self.registration_frame, "Please accept the terms and conditions",
                                      30,"brown",clr_var['wgt_bg'], 8, 2)
            return

        # make sure user has selected terms and condition and submit btn is enabled to proceed
        if self.enable_button:
            self.conf_psswd_entry.unbind("<KeyRelease>")

            # create a user object to store the entries values from the registration form
            # pass the user object into insert_user function without needing to pass 3 different values to insert user function
            self.user = User(self.usrnm.get(),self.email.get(),self.conf_passwrd.get())

            for key, value in self.user.__dict__.items():
                key = key.replace("_","")
                # check for user details in the database to only allow unique user entries
                check = self.check_entry_info(self.user, key, value, self.registration_frame)
                # return if duplicate value found
                if not check:
                    return
        
            # insert user details into database
            try:
                insert_user(self.user)
            # catch the null values error operational error, Unique constraint failed error Integrity error and anyother sql error
            except (InterfaceError, OperationalError, IntegrityError) as e:
                self.display_label_widget(self.display_label, self.registration_frame, 
                                            "Error with the server. Please try again later",30,"brown",clr_var['wgt_bg'], 8, 2)
                return
            

            # remove the registration window and open login window
            self.reg_full_window.destroy()
            self.Login = Login_form(self.mster, self.mode) 

            # show success message 
            messagebox.showinfo(title="Registration Successful", message="Your have successfully registered")

        # else raise error label if any of the entry field is empty
        else:
            self.display_label_widget(self.display_label, self.registration_frame, "Please fill the fields in order",30,"brown",clr_var['wgt_bg'], 8, 2)


    def change_to_Login_frame(self):
        """ destroy the registration window and open the login window"""
        self.reg_full_window.destroy()
        self.Login = Login_form(self.mster, self.mode) 




class Login_form(Common_attributes_and_methods):
    """class for all the widgets for the Login form frame"""

    def __init__(self, mster,mode):
        super().__init__(mster)
        # reflect color changes when user opens the registration form when logged out after changing the color mode of the app
        # reflect default colour changes when user switches to registration form from login form during next session after user has change the color mode in previuos session and
        # color variables is based on the default mode of the app 
        # which is either by default at the start of the app or when user changes the color mode in the app
        global clr_var
        clr_var = helpers.clr_var

        self.mster = mster
        self.mode = mode

        #cover the entire root window with login window frame
        self.log_full_window = Frame(self.mster, name="log_full_window", bg=clr_var['frm_bg'])
        self.log_full_window.pack(fill="both", expand=True)

        #login window on which image and login form will be placed
        self.Login_window = Frame(self.log_full_window, bg=clr_var['wgt_bg'])
        self.Login_window.pack(expand=True)

        self.label_imageL = Label(self.Login_window,anchor="center", border=0,bg=clr_var['wgt_bg'])
        self.label_imageL.pack(side="left",pady=(0,30))
        # function that opens and resizes and colors the background of the image and adds to the label widget
        image_widget(self.label_imageL,"images/vecteezy_stock_market.jpg",(400,300), color=clr_var['wgt_bg'])


        # create a Login Frame
        self.Login_frame = Frame(self.Login_window,name="login_frame",width=320,height=250,bg=clr_var['wgt_bg'])
        self.Login_frame.pack(side="left",pady=(70,20))
        self.Login_frame.grid_propagate(0)

        self.Login_title = Label(self.Login_frame,text="Log In", bg=clr_var['wgt_bg'], fg=clr_var['btn_bg'],
                                  font=clr_var['fontM14']).grid(row=0,columnspan=2, padx=10,pady=10)

        self.usrnm_log = StringVar()

        # username entry frame and entry
        self.usrnm_entry_log_frame = Frame(self.Login_frame, bg=clr_var['wgt_bg'])
        self.usrnm_entry_log_frame.grid(row=1, column=0,columnspan=2,padx=20,pady=10,sticky="w")

        self.usrnm_entry_log = make_entry(self.usrnm_entry_log_frame,self.usrnm_log,
                                            "Username",font=clr_var['fontM11'])
        self.usrnm_entry_log.bind("<KeyRelease>", self.enable_submit_btn)


        self.passwrd = StringVar()

        # password entry frame and entry
        self.psswd_entry_frame = Frame(self.Login_frame, bg=clr_var['wgt_bg'])
        self.psswd_entry_frame.grid(row=2, column=0,columnspan=2,padx=20,pady=10,sticky="w")

        self.psswd_entry, self.show_button = make_entry(self.psswd_entry_frame,self.passwrd,"Password",
                                                        func=lambda t="Button3 clicked",frame=self.psswd_entry_frame: self.show(t, frame),
                                                        image=self.show_image,font=clr_var['fontM11'],width=22,name="password")
        # the criteria for password pattern to that is allowed for user
        text = inspect.cleandoc(f"""Password requirements:
                    Has minimum 8 characters in length.
                    At least one uppercase English letter.
                    At least one lowercase English letter.
                    At least one digit.
                    At least one special character.""")

        tooltip_pass = ToolTip(self.psswd_entry, text=text)

        self.pass_ttip = ToolTip(self.show_button, text = "Show Password")


        # group the arguments togetther in a single function reference using partial
        self.validatePassword = partial(self.regex_password, frame=self.Login_frame, row=5, columnspan=2)

        # validate password is binded to password entry in hide_password function which clears the default entry first and then binds function to event
        self.psswd_entry.bind("<FocusIn>", lambda event, entry=self.psswd_entry : self.hide_password(event, entry))
        self.psswd_entry.bind("<Return>", self.check_info_and_login)

        # variable that will be used in self.show function in common attributes and methods class
        self.hide_button = ""

        #submit button with decoration and responsiveness
        self.submit_btn = make_button_dark(self.Login_frame,"Submit",func=self.check_info_and_login,
                                            state="disabled", width=20,font=clr_var['fontM10b']) 
        self.submit_btn.grid(row=3, column=0,columnspan=2,padx=25,pady=(10,5), sticky="w")

        # button to switch to registration form directly if user has not registered
        self.regist_frame = BooleanVar()
        self.reg_label = Label(self.Login_frame, text="Not signed up yet?",
                                fg=clr_var['btn_font_fg'],bg=clr_var['wgt_bg'], font=clr_var['fontM9'])
        self.reg_label.grid(row=4,column=0,sticky="e")
        self.regist_frame_btn = Checkbutton(self.Login_frame, text="Sign up",font=clr_var['fontM9'],
                                            cursor="hand2", fg=clr_var['btn_bg'],bg=clr_var['wgt_bg'],
                                           var=self.regist_frame, indicatoron=False, activeforeground=clr_var['btn_bg'],
                                            activebackground=clr_var['wgt_bg'],highlightbackground=clr_var['wgt_bg'],
                                           relief="flat",overrelief="flat", offrelief="flat", command=self.change_to_Regist_frame)
        self.regist_frame_btn.grid(row=4, column=1, sticky="w")

        # error label that will be configured in display label function in common methods and attributes class above
        self.display_label = Label(self.Login_frame, text="",width=30,wraplength=150)

        # create an empty dict to store the queried user information to establish session in the dashboard window
        self.session_dict = {}


    def change_to_Regist_frame(self):
        """destroy the login window and open the registration window"""
        self.log_full_window.destroy()
        self.Register = Registration_form(self.mster,self.mode) 


    # Function to save the input by the user in the GUI form
    def check_info_and_login(self, *args):
        """check if any entries are empty , check if password matches regex pattern,
            check user details in database if all conditions are clear then destroy login window
            open dashboard window, if there is any error display error message"""
        # remove the keyrelease event from conf_password entry to stop showing the error label on password entry
        # and show the error label on any error raise in the check_info function on pressing submit button
        self.psswd_entry.unbind("<KeyRelease>")
        # set the focus on window in order to avoid highlighting any widget on error or logout
        self.Login_window.focus_set()
        # check is usrname and password fields are not empty and regex validation is complete
        if not self.regex_validation and self.usrnm_log.get() != "" and self.passwrd.get() != "":
            # check the user details in the database
            user_query = query_user_login(self.usrnm_log.get())
            # check if user_details is in database and submit button is enabled
            if user_query and self.passwrd.get() in user_query and self.enable_button:

                # session dictionary to send into dashboard for the particular user to show up his specific details
                self.session_dict = {'id': user_query[0],'username':user_query[1], 'email':user_query[2],
                                'password': user_query[3],"cash":user_query[4],"profile_image":user_query[5],
                                'current_value':user_query[6]} 

                # remove the logging window  and load the dashboard window
                self.log_full_window.destroy()
                login_class = Login_form
                self.dashboard_window = Dashboard_window(self.mster, self.session_dict, self.mode,login_class )

            else:
                # display the error message label on incorrect details
                self.display_label_widget(self.display_label, self.Login_frame,
                                             "Username or password is incorrect",
                                              30,"brown",clr_var['wgt_bg'], 5, 2)


        else:
            # show the error when any of the fields are empty
            self.display_label_widget(self.display_label, self.Login_frame, "Please enter Username or password",
                                        30,"brown",clr_var['wgt_bg'], 5, 2)
                                        

def main():
    # import time
    # start = time.perf_counter()
    print("before time", time.perf_counter()-start)

    root = Tk()

    app = AppWindow(root=root, title="Trade Stocks", geometry="800x500+100+100")
    print("time", time.perf_counter()-start)

    root.mainloop()
if __name__ == "__main__":
    main()
































    