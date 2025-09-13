import pytest
import requests
from project import AppWindow
from helpers import check_market_time,color_resize_images
from window import lookup_latest
from tkinter import Tk


def test_check_market_time():
    assert check_market_time() == False

def test_color_resize_images(mocker):
    assert color_resize_images('images/bin.png','red',(17, 17)) == True
    with pytest.raises(FileNotFoundError):
        color_resize_images('bin.png')

    with pytest.raises(TypeError): # typeerror because size is not mentioned
        color_resize_images('images/bin.png')

def test_lookup_latest():
    assert isinstance(lookup_latest('KO'),dict)
    assert isinstance(lookup_latest('KO')['price'],float)
    with pytest.raises(requests.exceptions.HTTPError):
        lookup_latest('KO0000')


@pytest.fixture(scope='module') 
def setup():
    # setup operations
    root = Tk()
    app = AppWindow(root=root, title="Trade Stocks", geometry="800x500")
    
    yield root,app

    # teardown operations
    root.update_idletasks()
    root.quit()
    root.destroy()


def test_change_to_regist_frame(setup):
    root,app = setup
    app.Login.change_to_Regist_frame()
    assert app.Login.Register.reg_full_window.winfo_viewable() == True
    assert app.Login.Register.reg_full_window.winfo_ismapped() == True
    assert len(app.Login.Register.reg_full_window.winfo_children()[0].winfo_children()[1].winfo_children())==10

def test_change_to_Login_frame(setup):
    root,app = setup
    app.Login.Register.change_to_Login_frame()
    assert app.Login.Register.Login.log_full_window.winfo_viewable() == True
    assert app.Login.Register.Login.log_full_window.winfo_ismapped() == True

def test_check_label(setup):
    root,app = setup
    app.Login.Register.Login.psswd_entry.focus_set()
    app.Login.Register.Login.psswd_entry.update()
    # simulating keypress/return event through test
    app.Login.Register.Login.psswd_entry.event_generate("<KeyPress-a>")
    app.Login.Register.Login.psswd_entry.update()
    app.Login.Register.Login.psswd_entry.event_generate("<KeyRelease>")
    app.Login.Register.Login.psswd_entry.update()

    assert app.Login.Register.Login.display_label.winfo_ismapped() == True
    assert app.Login.Register.Login.display_label.cget('text') == "Password does not match pattern"
    assert app.Login.Register.Login.display_label.cget('text') != "Password  match pattern"
    assert app.Login.Register.Login.passwrd.get() == 'a'




