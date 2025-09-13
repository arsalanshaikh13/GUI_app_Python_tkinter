import  time
import itertools
import os

from PIL import ImageTk, Image , ImageColor
from tkinter import  Button, Entry,Frame, ttk, StringVar
from tkcalendar import  DateEntry


# add only the attributes that needs to be check for  every unique user at the time of registration
# so no need to put in cash_balance as attribute because that will be same for every user at registration
class User:
    """ user class encapsulates in one user object all the values required 
        to insert/update into user table in database and we just need to pass the user object 
        in the function that deals with insert/update values in the database"""
    def __init__(self, username=None, email=None, password=None):
        self._username = username
        self._email = email
        self.password = password

    def __repr__(self):
        return f"User '{self.username}', '{self.email}'"

    @property
    def username(self):
        return self._username

    @property
    def email(self):
        return self._email

    def __repr__(self):
        return f"User {self._username} {self._email}"


class Transaction:
    """ the attributes of the transaction class are based on the transaction_record table
        so that the attributes of transaction class can then passed on to insert values in the transaction_records table
        transacation class helps to encapsulate in one object the  values  required to insert into transaction records table in the database
        so we just need to make the transaction object entering values for its attributes and then just passing the transaction object
        as argument to the function dealing with inserting transaction details into database 
        and just using the attributes of transaction object as values to enter """
    def __init__(self, user_id=0, symbol="NA", name="NOT APPLICABLE", share_price=0, qty=0, total_cost=0, time=None, types=None, ) :
        self.user_id = user_id
        self.company_symbol = symbol
        self.company_name = name
        self.share_price = share_price
        self.quantity = qty
        self.total_cost = round((self.share_price * self.quantity),2) if total_cost == 0 else total_cost
        self.transaction_time = time
        self.transaction_type = types


    def __repr__(self) :
        return f"Transaction {self.user_id}"


class Portfolio:
    """ Portfolio class encapsulates into one object required to insert/update the values
        in the portfolio_records table in the database so that we can just pass the portfolio object
        into the function that deals with insert/update values in the database"""
    def __init__(self, user_id=0,company_symbol=None, company_name=None, share_owned=None, current_price=None, current_value=None) :
        self.user_id = user_id
        self.company_symbol = company_symbol
        self.company_name = company_name
        self.share_owned = share_owned
        self.current_price = current_price
        self.current_value = current_value #self.share_owned * current_price

    def __repr__(self):
        return f"Portfolio {self.user_id}"



# maintaining the dict of all the colors used in the app helps in maintaining, 
# manipulating the colors of different widgets in the app and test the app under different colors, 
# also using the reference from dict instead of hard coding the colors directly helps in automating 
# the different colors combination, utilize the main advanatge of computer programming and higher-level languages
# is of using the reference everywhere so that we need to only change the variables at one place and 
# the changes get reflected in all the places where the references are used, 
# since many places uses the same reference we can optimize and  keep the reference count minimum,
# because if we hard code similar values it will create more references to the same object 
# which might cause problems in garbage collection, memory leak because despite removing the references 
# to the object we might still have some objects/references to the object remaining which will make the 
# object(everything in python is object) live longer against our wishes and cause memory leak and
# increase the size of the app, using the references from dict we can add 
# or remove colors hex code and the changes will be reflected at all the places 
# where references are used and when we remove the color from the dictionary
# the color string /object gets removed/dereferenced and can be easily garbage collected, 
# and color hexcode string/object won't live longer and doesn't cause memory leak,
# because removing the color from the dictionary we have effectively remove the main /only 
# reference to the color object so we optimize the code efficiently 

# creating a global dict for storing colors and font sizes as variables
#  White background
clr_var_light = dict(
    #colors
    frm_bg = "#eaeaea" ,
    wgt_bg = "#fbfbfb",
    ttl_fg ="#326fa8",
    color_0 = "white",
    btn_bg = "#3d90d9",
    btn_shd_bg = "#57a1f8",
    brd_crm = "#82aef5",
    scroll_bg="#dadada",
    scroll_active = "#aaaaaa",
    selected = "#347083",
    frm_btn_shd_bg = "#1dc29e",
    btn_font_fg = "#494949", 
    btn_font_fg1 = "#404040",
    dark_btn_fg = "#eaeaea",
    shd_bg = "#f5f5f5",

    # font_sizes
    fontM14 = ("Microsoft Yahei UI Light",14,"bold"),
    fontM10b = ("Microsoft Yahei UI Light",10,"bold"),
    fontM11b = ("Microsoft Yahei UI Light",11,"bold"),
    fontM11 = ("Microsoft Yahei UI Light",11,),
    fontM9 = ('Microsoft Yahei UI Light',9),
    fontM8b = ("Microsoft Yahei UI Light",8,"bold"),

    fontS14 = ("sans-serif",14,"bold"),
    fontS13 = ("sans-serif",13,"bold"),
    fontS10 = ("sans-serif",10,),
    fontS11b = ("sans-serif",11,"bold"),
    fontS11 = ("sans-serif",11),
    fontS9b = ("sans-serif",9,"bold"),
    fontS9 = ("sans-serif",9),
    fontS8b = ("sans-serif",8,"bold"),
    fontS8 = ("sans-serif",8)
    )

# dark background
clr_var_dark = dict(
    # colors
    frm_bg = '#202020' ,
    wgt_bg = '#404040',
    ttl_fg ="#57a1f8",
    color_0 = "black",
    btn_bg = "#3d90d9",
    btn_shd_bg = "#57a1f8",
    brd_crm = "#82aef5",

    scroll_active="#909090",
    scroll_bg="#606060",
    selected = "#347083",

    frm_btn_shd_bg = "#1dc29e",
    btn_font_fg = "#eaeaea",
    btn_font_fg1 = '#f5f5f5',
    dark_btn_fg = "#eaeaea",
    shd_bg = '#303030',

    #font_sizes
    fontM14 = ("Microsoft Yahei UI Light",14,"bold"),
    fontM10b = ("Microsoft Yahei UI Light",10,"bold"),
    fontM11b = ("Microsoft Yahei UI Light",11,"bold"),
    fontM11 = ("Microsoft Yahei UI Light",11,),
    fontM9 = ('Microsoft Yahei UI Light',9),
    fontM8b = ("Microsoft Yahei UI Light",8,"bold"),

    fontS14 = ("sans-serif",14,"bold"),
    fontS13 = ("sans-serif",13,"bold"),
    fontS10 = ("sans-serif",10,),
    fontS11b = ("sans-serif",11,"bold"),
    fontS11 = ("sans-serif",11),
    fontS9b = ("sans-serif",9,"bold"),
    fontS9 = ("sans-serif",9),
    fontS8b = ("sans-serif",8,"bold"),
    fontS8 = ("sans-serif",8)
)
# set the default clr_var to be used in the app
clr_var = clr_var_dark

def check_market_time():
    """convert the localtime into string and then converting the string to float to check for the time
        falling in the time range of market timing"""
    # get the localtime
    now = time.localtime()
    # convert localtime into string format
    current_time = time.strftime("%H:%M:%S", now)

    hour, minute, seconds = current_time.split(':')
    
    time_float = float(hour) + float(minute)/60
    # check for market timings
    # market timing IST 19:00 pm and 1:30 am equivalent to 9.30am and 4pm in US
    if time_float >= 9 or time_float <= 1.5:  
        return True

    return False

def dollar_format(value):
    return f"${abs(value):.2f}"

def round_format(value):
    return round(value,2)

#####################
#IMAGE MANIPULATION
#####################

def image_widget(widget,file_path,resizetuple,color=clr_var['btn_shd_bg'],no_colour=False):
    """function that opens and resizes and colors the normal image using color_resize_images function
        then retrieves the alterned name of image_file created and saved by color_resize_images function
        returns the photoimage to be used in the tkinter widget """
    
    # if the image has no_colour to true then set the color to none in order
    # to append "none_color" to the imagename 
    # and also retrieve the same image with appended none_color name
    if no_colour:
        color = None 
    
    # colors and resizes the all the images and saves it to the directory (for the first time , 
    # for the next and subsequent times if it finds the image is already present 
    # in the directory then it returns before altering the image color or size ) 
    # resizing and coloring the image and saving them in the directory helps in saving computation everytime the user opens the app
    # because image_widget will then just open the resized/colored image from the directory rather than resizing the image every time the app is opened
    # which makes the app faster to load and saves on computation power
    color_resize_images(file_path, color,resizetuple,no_colour)

    # change file path of all the images to access the image during the opening of the app and browsing the app
    # when we are saving the img we want to preserve the path so avoid changing the path when saving the image
    file_name,file_ext = os.path.splitext(file_path)
        
    # append the size and color to string of the image file path
    #  inside directory for the particular widgets in order 
    # to retrieve those altered imagefile path name images 
    # from the directory which was saved by the color_resize_images function
    # retrieval of the image is faster with faster I/O speeds than actually unnecessary resizing all the images 
    # everytime user opens the app which unnecessarily consumes computational power everytime user opens the app
    if "default_user" in file_path or no_colour:
        file_path = os.path.join(file_name + f"_{resizetuple}{color}_color" + file_ext)
    else:
        file_path = os.path.join(file_name + f"_{color}_color" + file_ext)
    
    # open the image from the file path and convert the image into photoimage object
    # which is required to put the images onto tkinter widgets
    with Image.open(file_path) as img:
        photoimage = ImageTk.PhotoImage(img)

    # return photo image for show and hide password buttons
    if "eye" in file_name or "hidden" in file_name:
        return photoimage
    # configure the image option of the widgets and also the widget object
    # because garbage collector deletes the image if the image does not have reference 
    # from 2 attributes/variables as in the widget option and widget object attribute
    widget.image = photoimage
    widget['image'] = photoimage

def color_resize_images(file, color=clr_var['btn_shd_bg'],resizetuple=None,no_colour = False): 
    """takes the file_path of the image checks if the image is already present in the directory,
        if the image is present then return from the function to avoid further computation and iteration on the image
        if image is not present in the directory then checks the file_path has valid extension for images
        and then checks if the image supplied needs to be colored or not by checking no_colour bool
        if image needs to be colored then loop through the pixelmap of the image and change the appropriate pixel values
        as per the color and the resize and the save the image with altered image_file name 
        appending size and color to image name in directory and if image does not need to be colored
        then just resize image and save it to directory with size altered to the image_file name
        saving the  resized the image inorder to save the space on the directory
        and also help in faster loading of the image in the app"""
        

    # split the filename to get the file name and file extension
    file_n,file_ext = os.path.splitext(file)
    # extract the image name from file
    file_n = file_n.partition('/')[2]

    # check if the already an image with the particular color or particular color and size  
    # having its filenamed appended with color name and size value in its filepath is present in the directory
    # if the image is present then return so that we can avoid the below computation again
    if f"{file_n}_{color}_color{file_ext}" in os.listdir(os.getcwd()+ "/images"):
        return True

    elif  f'{file_n}_{resizetuple}{color}_color{file_ext}'in os.listdir(os.getcwd()+ "/images"):
        return True

    if  file_ext in [".jpg", ".png"] :

        with Image.open(file).convert(mode="RGBA") as img1:

            # since we don't want to load pixelmap of the image which we don't want to color 
            # set the pixdata variable as pointer to img1 so in this way pixdata 
            # will not consume memory of pixelmap of no_color image
            # if we want to color the color the then load the pixelmap in to pixdata variable
            pixdata = img1.load() if not no_colour else img1

        if not no_colour:
            # get the rgb values of the color from argument
            RGB_colors = ImageColor.getcolor(color, mode="RGB")

            # for images in registartion and login frame which has separate windows and are big in size and 
            # requires long time to change the pixeldata of the image , the logic for those images is different
            # because those images just have their background colored as per the color mode 
            # and rest of the image is intact and not colored
            if file_n in ["8432_freepik","vecteezy_stock_market"]: 
                for x,y in itertools.product(range(img1.size[0]),range(img1.size[1])):

                    if pixdata[x, y] == (255, 255, 255, 255):
                        pixdata[x,y] = (*RGB_colors,255) 
            # for all the other images that have transparent background
            # which blends with the background color of the widgets 
            # so no need to change the background for those images
            # but those images needs to be colored to match the theme of the app
            # so the logic below changes the pixel data as per color values to change the color the images
            else:
                for x,y in itertools.product(range(img1.size[0]),range(img1.size[1])):

                    if pixdata[x,y][-1] > 15:
                        pixdata[x,y] = (*RGB_colors,255)


            # when file has "jpg" as extention convert the mode of the image to rgb,
            # because "jpg" files do not support rgba mode
            if file_ext == ".jpg":
                img1 = img1.convert(mode='RGB')


        # resize the image regardless of color or non color
        # when the imagefile is passed as the argument to this function
        img1 = img1.resize(resizetuple, Image.Resampling.LANCZOS)
                
        # save the colored and resized image with altered filename in the directory
        # for faster retrieval from image_widget function 
        # and also to save size on the disk for resized images which consume less memory
        if "default_user" == file_n or no_colour:
            img1.save(f'images/{file_n}_{resizetuple}{color}_color{file_ext}')
        else:
            img1.save(f'images/{file_n}_{color}_color{file_ext}')
    return True

#####################
# FUNCTIONS FOR CUSTOM WIDGETS
#####################

def config_change(widget,*args,**kwargs):
    """ change the configuration of the widget on mouse enter or leave
        config_change can change configuration maximum two widgets and minimum 1 widget
        arguments to be written for kwargs bg1='yellow', bg='red' first write change value
        then follow it up by restore/normal value, 
        using kwargs we can change the same widget's  any configuration
        for args write the arguments as widget, 'bg', 'red','yellow'
        using args we can change any option of other widget """
    # in kwargs same widget's options is mentioned
    # in args the different widgets options are mentioned
    # ex frame_below's color option are mentiodn in args and
    # buttons options are mentioned in the kwargs in make_buttons function in dashboard
    def on_enter(event):
        for index,keys in enumerate(kwargs.keys()):
            # even keys indicate the change value of widget option, ex bg1,bd1
            if index % 2 == 0: 
                # since index starts with 0 -> even no keys are the keys for change which followed by restore keys which should match with default keys
                # ex relief1 = "raised" is change we want to acheive over hover and relief1 is even numbered in kwargs
                # relief = "sunken" is restore which is same as default value for the widget
                # all the change values end with "1" so in order to use those change values we need to remove "1" from the end
                widget[keys[:-1]] = kwargs[keys]

        # in kwargs same widget's options is mentioned
        # in args the different widgets options are mentioned
        # ex frame_below's color option are mentiodn in args in make_buttons function in dashboard

        if args:
            # here args is used to specifically alter the color of other widget 
            # during the event on frame ex changing color  of frame_below frame to red
            # ex need to write arguments as frame_below,"bg", "red",
            # args[0]= frame_below,args[1]="bg" ,args[2]='red'
            # args[0] is the name of the widget whose options is to be changed
            # args[1] is widget option ex. bg, bd ,args[2] is the value of widget option ex. "red"
            # args can be used to change any option of the widget of any widget
            # args[0][args[1]] = args[2]
            other_widget = args[0]
            other_widget_option = args[1]
            other_widget_option_value = args[2]
            other_widget[other_widget_option] = other_widget_option_value


    def on_leave(event):
        for index, keys in enumerate(kwargs.keys()):
            # odd keys representing normal/restore widget option of the buttons
            if index % 2 == 1: 
                widget[keys] = kwargs[keys]

        if args:
            # if user wants to alter the color of the widget either back to original color or completely to new color from original color 
            # ex changing color back to original/restore version of the frame 
            #  need to write arguments as frame_below,"bg", "yellow",
            # args[0]= frame_below,args[1]="bg" ,args[3]='yellow'
            # args[0] is the name of the widget whose options is to be changed
            # args[1] is widget option ex. bg, bd ,args[3] is the value of widget option ex. "yellow" the original color
            # args[0][args[1]] = args[3]
            other_widget = args[0]
            other_widget_option = args[1]
            other_widget_option_value = args[3]
            other_widget[other_widget_option] = other_widget_option_value

    widget.bind("<Enter>",  on_enter )
    widget.bind("<Leave>",  on_leave )



def change_widget_values_and_config_dict(widget_values,config_dict,**kwargs):
    """ changes widget_values and config_dict values by updating existing keys in the dictionaries
        or adding new keys to the both dictionaries"""
    # bool to indicate addition of widget option to config_dict
    add_config= False
    for key in kwargs.keys():
        # change existing widget options values
        if key in widget_values.keys():
            # update values for existing keys in widget_values
            widget_values[key] = kwargs[key]  
            # when widget option already present in widget but not present in config_dict and
            # or when  widget_option key was added to  widget_values in the previous loop in "else" condition
            # also we have added its change value (ex. bg1 value for bg") in previous loop to config_dict
            #  thats why bool is true now so add its restore version (ex. bg value for bg1) to config_dict
            if add_config:
                # add new values to config_dict whose change version is already added before
                # ex. if bd1 is added in config_dict then only add bd
                config_dict[key] = kwargs[key] #
                add_config= False

        # update values for existing keys in config_dict
        # ex background,relief, the widget_option already present in config_dict to change their values
        elif key in config_dict.keys():
            config_dict[key] = kwargs[key] 

        # add new key-values ending with 1 for in config_dict
        # only add widget option key ending with 1 to config_dict to alter in config_change  function
        # when key is not already present in config_dict.keys()
        # ex background1,relief1, where 1 is the last character and not present in config_dict
        elif "1" in key[-1:] : 
            config_dict[key] = kwargs[key] 
            # bool indicates we have added widget option to config_dict
            add_config = True 

        # add new key-values for in widget_values
        # only add widget_option not ending  with 1 to alter in config change 
        # when key is not already present in widget_values.keys()
        # ex background,relief,
        else:
            widget_values[key] = kwargs[key]
            # since totally new widget option added above so  obviously it won't not present in config dict
            # add_config is true means its change version is already added and now restore needs to be added
            # so add the restore version to config change, 
            if add_config:
                # add new values to config_dict whose change version is already added before
                # ex. if bd1 is added in config_dict then only add bd
                config_dict[key] = kwargs[key] #
                add_config= False
    


def make_button_dark(frame, text="set text",  func=None,**kwargs):
    """ add decorations to button and adds responsiveness on hover
        and is able to take any unique or duplicate arguments of widget options
        for buttons and configuration change  and also
        for any additional widget options on buttons through **kwargs
        kwargs allow any unique additional widget options for buttons and
        when adding existing widget options for configuration_change for hover effects
         through kwargs user also has to add its change version ending with 1
        if they want to reflect the  change version on hover using config_change function
        ex. bg,bd  are existing widget option and write change value ending with 1 ex bg1,bd1
            make_button_dark(frame,text,bg1="red",bg="yellow")
        makes buttons with darker shade that gets the attention for call-to-action like submit,
        transaction buttons like buy,sell,get_quote,search"""

    widget_values = dict(bg=clr_var['btn_bg'],fg=clr_var['dark_btn_fg'],
                        bd=0,cursor="hand2",font=clr_var['fontS11b'],width=10,
                        activebackground=clr_var['btn_bg'],
                        activeforeground = clr_var['dark_btn_fg'] ,relief="sunken")
    config_dict = dict(bg1=clr_var['btn_shd_bg'],bg=clr_var['btn_bg'],relief1="raised",relief="sunken")

    if kwargs:
        change_widget_values_and_config_dict(widget_values,config_dict,**kwargs)

    widget_btn = Button(frame, text=text, **widget_values,
                     command=func)
    # bind the focus events on button to change its configuration on hover
    config_change(widget_btn,**config_dict)
    return widget_btn

def make_button_light(frame,text,func=None,**kwargs):
    """ same as make_button_dark,
        makes button that pops up, changes shade , changes font color on hover
        makes button in lighter shade more blending with background of the app
        ex. previous and next button on transaction history table"""
    widget_values = dict( bg=clr_var['wgt_bg'],bd=0,
                        activebackground=clr_var['wgt_bg'],fg=clr_var['btn_font_fg'],
                        font=clr_var['fontS10'],cursor="hand2",relief="sunken",
                        activeforeground=clr_var['btn_font_fg'])
    config_dict = dict(bg1=clr_var['shd_bg'],bg=clr_var['wgt_bg'],
                  relief1="flat", relief="sunken")
    if kwargs:
        change_widget_values_and_config_dict(widget_values,config_dict,**kwargs)

    widget_btn = Button(frame, text=text, **widget_values,
                        command=func)
    # bind the focus events on button to change its configuration on hover
    config_change(widget_btn,**config_dict)
    return widget_btn

def placeholder(tentry,message):
    """set the default message on the entry and then when user focuses in on the entry clear the entry"""
    def password_place(event):
        """ hide the password typed """
        tentry.delete(0,'end')
        tentry.config(show="*")

    def on_leave(event):
        """clear the typed user details and show default message text"""
        if tentry.get() == "":
            tentry.insert(0,message)
            tentry.config(show="")


    # delete any previous entries and show default placeholder message text
    tentry.config(show="")
    tentry.delete(0,'end')
    tentry.insert(0,message)

    # set binders on event
    if "Password"  in message:
        tentry.bind("<FocusIn>",  password_place)
    else:
        tentry.bind("<FocusIn>", lambda event: tentry.delete(0,'end')) 


    tentry.bind("<FocusOut>",  on_leave)


def make_entry(frame,text,  message,title=None,func=None,image=None,**kwargs): 
    """ makes entry with highlighted frame line at the bottom for effects and if image given
        then adds the image to the side of the entry"""
    entry_values = dict( textvariable=text,bd=0,font=clr_var['fontS11'],fg=clr_var['btn_font_fg'],
                        bg=clr_var['wgt_bg'],width=25,show="",insertbackground=clr_var["btn_font_fg"])
    if kwargs:
        for key in kwargs.keys():
            # update existing entry options
            if key in entry_values.keys() :
                entry_values[key] = kwargs[key]
            else:
                # add new entry options
                entry_values[key] = kwargs[key]
    entry = Entry(frame,**entry_values)
    
    # if image is also needed with entry 
    # ex show/hide password button in login that comes along with entry
    if image:
        image_button = Button(frame, image=image, cursor="hand2", 
                              command=func, relief='flat',bd=0,
                              activebackground=clr_var['wgt_bg'],
                              background=clr_var['wgt_bg'])
    
    # highlight colored frame below the entry
    frame_below = Frame(frame,bg=clr_var['btn_font_fg1'],height=1.5) 
    # for frames used in transaction modals
    if frame.winfo_name() == "trans_frame":
        entry.config(width=20)
        entry.pack(pady=(10,0))
        # update the entry to get its width as per screen size after mapped onto screen
        entry.update()
        frm_width =  entry.winfo_width()
        frame_below.config(width=frm_width)
        frame_below.pack(pady=(0,10))
        if func :
            entry.bind("<Return>",lambda event: func(title,event))
    # for registration and login frames we are using grid geometry so putting those in separate condition
    else:
        entry.grid(row=0,column=0)
        
        # update the entry to get its width as per screen size after mapped onto screen
        entry.update_idletasks() 

        frm_width = entry.winfo_width()
        colspan=1

        if image:

            image_button.grid(row=0,column=1)
            # update the entry to get its width as per screen size after mapped onto screen
            image_button.update_idletasks()
            frm_width = entry.winfo_width() + image_button.winfo_width()
            colspan=2


        frame_below.config(width=frm_width)
        frame_below.grid(row=1,column=0,columnspan=colspan,sticky="w")

    placeholder(entry,message)
    if image:
        return entry,image_button
    return entry



def option_menu(style_widget, frame,default_value,optionlist,func=None, trace_var=None):
    """ create a customized ttk option menu and configures style of customized option menu
        custom elements gives the widget options to configure/change their style
        which current theme's elements do not provide that's why create custome elements"""
    
    # list of custom elements to create
    elements_list = ["Custom.Menubutton.border","Custom.Menubutton.focus",
                     "Custom.Combobox.downarrow","Custom.Menubutton.padding",
                     "Custom.Menubutton.label"]
    for element in elements_list:
        if element not in style_widget.element_names():
            # create custom elements from "default" theme in current theme
            style_widget.element_create(element, "from", "default")
    # create the customized layout for menubutton style using custome elements created
    style_widget.layout("Custom.Menubutton",
                            [('Custom.Menubutton.border', {'sticky': 'nswe', 'children':
                                [('Custom.Menubutton.focus', {'sticky': 'nswe', 'children':
                                    [('Custom.Combobox.downarrow', {'side': 'right',
                                        'sticky': ''}), ('Custom.Menubutton.padding', {'sticky': 'we', 'children':
                                        [('Custom.Menubutton.label', {'side': 'left', 'sticky': ''})]
                                    })]
                                })]
                            })]
                        )
    # configure options for the style of ttk menubutton widget
    style_widget.configure("Custom.Menubutton",background=clr_var['wgt_bg'],font=clr_var['fontS11'],
                                foreground=clr_var['btn_font_fg'],arrowcolor=clr_var['btn_font_fg'],
                                borderwidth=0, relief="flat", padding=5)
    # configure change in shaded of widget when user hovers over the option menu
    style_widget.map("Custom.Menubutton",
                            background=[('active',clr_var['shd_bg'])])


    if not trace_var:
        trace_var = StringVar()
    option_widget = ttk.OptionMenu(frame, trace_var, default_value,*optionlist, command=func)
    option_widget.config(style="Custom.Menubutton",cursor="hand2")
    # configure the style options of  menu of the menubutton
    option_widget['menu'].config(bg=clr_var['wgt_bg'],font=clr_var['fontS11'],
                                    fg=clr_var['btn_font_fg'],activebackground=clr_var['scroll_active'],
                                    selectcolor=clr_var['btn_font_fg']
                                    ) 
    return option_widget

# dateentry widget in tkinter inherits from ttk.Entry but uses the layout of combobox
# so we have to structure our layout on basis of combobox, and do the style configuration for ttk.Entry as well as the elements created from combobox
def date_entry(style_widget, frame,func1=None,func2=None):
    """ create custom date_entry as per the theme of the app
        custom elements gives the widget options to configure/change their style
        which current theme's elements do not provide that's why create custome elements"""
   
    elements_list = ['my.Combobox.field','my.Combobox.border','my.Combobox.downarrow',
                    'my.Combobox.padding','my.Combobox.textarea','L.Button.leftarrow',
                    'R.Button.rightarrow']
    # create custom elements from "default" theme
    for element in elements_list:
        if element not in style_widget.element_names():
            style_widget.element_create(element,'from','default')

    # custom combobox layout
    style_widget.layout("my.Combobox",
                            [('my.Combobox.field',{'sticky':'nswe','children':
                            [('my.Combobox.border', {'sticky': 'nswe', 'children':
                            [('my.Combobox.downarrow',{'side': 'right', 'sticky': 'ns'}),
                                ('my.Combobox.padding', {'sticky': 'nswe', 'children':
                            [('my.Combobox.textarea', {'sticky': 'nswe'})]})]})]})])

    # due to customized layout widget style can be configured through these many options
    # because those custom elements allow for these widget options which current existing style do not allow
    style_widget.configure('my.Combobox',
                                background=clr_var['wgt_bg'],
                                fieldbackground=clr_var['wgt_bg'],
                                arrowcolor=clr_var['btn_font_fg'],
                                foreground=clr_var['btn_font_fg'],
                                borderwidth=0,font=clr_var['fontS10'],
                                insertcolor=clr_var['btn_font_fg'],
                                )
    style_widget.map('my.Combobox',
                            relief=[('active','flat'),('!disabled','flat')],
                            background=[('active',clr_var['shd_bg'])],
                            )
    
    search_date = DateEntry(frame, date_pattern="dd/MM/yyyy", locale="en_US",
                                style="my.Combobox")
    search_date.config(calendar_cursor="hand2")                            
    #   calendar_cursor changes the cursor for dateentry calendar opened
    #   but in order to change the cursor of the dropdown arrow to "hand2" on hover,
    #   first go to dateentry class in dateentry.py,
    #   then go to self.bind("<Motion>",self._on_motion)
    #   then go in the '_on_motion' function in dateentry.py
    #   change the ttk.Entry.configure(cursor='arrow') to (cursor='hand2') 
    #   in the if condition for active state,
    #   but this will only change the local copy of the dateentry class in our machine 
    #   and the default value for cursor will remain arrow everywhere
    #   this process is needed because dateentry inherits from ttk.Entry in _on_motion function
    #   ttk.entry is configured and not dateentry class so we have to change cursor in the dateentry.py module
    #   since only layout of combobox is used rather than widget so we cannot 
    #   change the cursor for dropdown arrow for our layout, because dropdown arrow comes in then 
    #   ttk.entry widget with combobox layout 
    #     # dateentry.py -> def _on_motion(self,event)


    search_date.bind("<<DateEntrySelected>>",lambda event, temp_entry=search_date: func1(event, temp_entry))
    # clear the entry to not show any default date when date entry is opened
    search_date.delete(0,'end')
    search_date.bind("<BackSpace>",lambda event, temp_entry=search_date: func2(event, temp_entry))

    # withdraw/remove the calendar when mouse leaves the calendar
    search_date._calendar.bind("<Leave>",search_date._on_focus_out_cal)
    search_date._calendar.config(background=clr_var['wgt_bg'], bordercolor=clr_var['color_0'],
                selectbackground=clr_var['selected'], font=clr_var['fontS9b'],foreground=clr_var['btn_font_fg'],
                headersbackground=clr_var['wgt_bg'], normalbackground=clr_var['frm_bg'],  
                normalforeground=clr_var['btn_font_fg'], headersforeground=clr_var['btn_font_fg'], 
                othermonthbackground = clr_var['scroll_bg'] ,othermonthwebackground = clr_var['scroll_bg'],
                weekendbackground = clr_var['shd_bg'],othermonthforeground = clr_var['scroll_active'],
                othermonthweforeground = clr_var['scroll_active'],  
                weekendforeground = clr_var['scroll_active'])

    # creating layout of calendar buttons based on -> 
    # calendar.py, line 751, def _setup_style, layout of buttons
    #  custom elements for leftarrow and rightarrow are already created above
    # creating new arrow element helps configure the style of arrow as per app theme's convenience
    style_widget.layout('L.TButton',
                        [('Button.focus',
                        {'children': [('L.Button.leftarrow', None)]})])
    style_widget.layout('R.TButton' ,
                        [('Button.focus',
                        {'children': [('R.Button.rightarrow', None)]})])

    style_widget.configure("L.TButton",background=clr_var['wgt_bg'],
                            arrowcolor=clr_var['btn_font_fg'], relief="flat")
    style_widget.configure("R.TButton",background=clr_var['wgt_bg'],
                            arrowcolor=clr_var['btn_font_fg'],relief="flat")

    # setting style configuration of the arrow buttons to month and year calendar buttons
    search_date._calendar._l_month.config(style="L.TButton")
    search_date._calendar._l_year.config(style="L.TButton")

    search_date._calendar._r_month.config(style="R.TButton")
    search_date._calendar._r_year.config(style="R.TButton")
    return search_date


def scroll_bar(style_widget,treeview_wgt,frame):
    """ customized scrollbar as per theme of the app
        scrollbar customization algorithm is inpired by this post

        https://stackoverflow.com/questions/28375591/
        changing-the-appearance-of-a-scrollbar-in-tkinter-using-ttk-styles
    """
    
    elements_list = ["My.Vertical.Scrollbar.trough","My.Vertical.Scrollbar.uparrow",
                    "My.Vertical.Scrollbar.downarrow","My.Vertical.Scrollbar.thumb","My.Vertical.Scrollbar.grip"]
    for element in elements_list:
        # on openining either transaction table or portfolio table first the below elements 
        # would have already been made and it will throw tcl error of duplicate element
        # check for duplicate elements when table is opened again
        if element not in style_widget.element_names():
            #  create every element from scratch because then only the color and feature changes
            #  will reflect on scrollbar, the default-vista scrollbar theme doesn't allow any changes,
            #  so keeping any element as default vista element will give the undesired look of the scrollbar
            style_widget.element_create(element, "from", "default")
    
    # configure style layout for custom scrollbar
    style_widget.layout("My.Vertical.TScrollbar",
        [('My.Vertical.Scrollbar.trough', {'sticky': 'ns','children':
            [('My.Vertical.Scrollbar.uparrow', {'side': 'top', 'sticky': ''}),
            ('My.Vertical.Scrollbar.downarrow', {'side': 'bottom','sticky': ''}),
            ('My.Vertical.Scrollbar.thumb', { 'sticky': 'ns','unit':'1','children':
                [('My.Vertical.Scrollbar.grip', {'sticky': ''})]
            })],
            })
        ])
    style_widget.configure("My.Vertical.TScrollbar",
                            troughcolor=clr_var['frm_bg'],
                            arrowsize=15, relief="flat",borderwidth=0)
    # style configuration for scrollbar under different states
    style_widget.map("My.Vertical.TScrollbar",
                        background=[('active',clr_var['scroll_active']),
                                    ('!disabled',clr_var['scroll_bg']),('disabled',clr_var['shd_bg'])],
                        arrowcolor=[('active',clr_var['frm_bg']),('!disabled',clr_var['btn_font_fg']),
                                    ('disabled',clr_var['btn_font_fg'])])


    scrollbar = ttk.Scrollbar(frame, orient='vertical', style="My.Vertical.TScrollbar",
                              command=treeview_wgt.yview)
    treeview_wgt.configure(yscroll=scrollbar.set)

    return scrollbar

def customize_treeview(style_widget,treeview_wgt):
    """makes the custom treeview style and custom treeview heading style as per the theme of the app
        customizing treeview style is inspired by this post
    
        https://stackoverflow.com/questions/42708050/
        tkinter-treeview-heading-styling/42738716#42738716
 
    """
    if "Custom.Treeheading.border" not in style_widget.element_names():
        # create custom tree heading border element from "default" theme to use in current theme
        style_widget.element_create("Custom.Treeheading.border", "from", "default")

    # configure the style layout for treeview heading using the custom element created
    style_widget.layout("Custom.Treeview.Heading", [
        ("Custom.Treeheading.cell", {'sticky': 'nswe'}),
        ("Custom.Treeheading.border", {'sticky':'nswe', 'children': [
            ("Custom.Treeheading.padding", {'sticky':'nswe', 'children': [
                ("Custom.Treeheading.image", {'side':'right', 'sticky':''}),
                ("Custom.Treeheading.text", {'sticky':'we'})
            ]})
        ]}),
    ])

    # configure the style layout for treeview
    style_widget.layout("Custom.Treeview", [
        ("Custom.Treeview.cell", {'sticky': 'nswe'}),
        ("Custom.Treeview.border", {'sticky':'nswe', 'children': [
            ("Custom.Treeview.padding", {'sticky':'nswe', 'children': [
                ("Custom.Treeview.treearea", {'sticky':'nswe'})
            ]})
        ]}),
    ])


    style_widget.configure("Custom.Treeview",
                            background= clr_var['wgt_bg'],
                            foreground=clr_var['btn_font_fg'],
                            fieldbwgt_bgackground= clr_var['wgt_bg'],
                            font=clr_var['fontS10'],
                            rowheight=25 ) 


    style_widget.configure("Custom.Treeview.Heading",
                                background=clr_var['btn_shd_bg'],
                                foreground = clr_var['dark_btn_fg'] ,
                                font=clr_var['fontS11'],
                                relief="flat"
                                )
    # configure the style of treeview when row is selected
    style_widget.map('Treeview',background=[('selected',clr_var['selected'])])
    # configure the style of treeview heading when heading is pressed or mouse is hovered over heading
    style_widget.map("Custom.Treeview.Heading",
                            relief=[('pressed','sunken'),('active','groove')])
    # set treeview widget style                         
    treeview_wgt.config(style="Custom.Treeview")
    # add colors to the rows
    treeview_wgt.tag_configure("oddrow",background=clr_var['frm_bg'])
    treeview_wgt.tag_configure("evenrow",background=clr_var['wgt_bg'])
