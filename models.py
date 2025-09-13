
from sqlite3 import connect
from contextlib import closing


def create_user():
    """ creates user table in the database"""
    # context manager closes connection,commits/rollbacks the conn object,
    # closes the cursor on leaving the context manager
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        cursor.execute(""" CREATE TABLE IF NOT EXISTS user (
                        id integer PRIMARY KEY ,
                        username TEXT UNIQUE NOT NULL,
                        email TEXT UNIQUE NOT NULL,
                        cash_balance INTEGER NOT NULL DEFAULT 0,
                        time DATETIME DEFAULT (DATETIME('now', 'localtime')),
                        password TEXT,
                        profile_image TEXT, 
                        current_value INTEGER NOT NULL DEFAULT 0
                        )""")
                        

def insert_user(usr):
    """ insert userdetails into the table in the database"""
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        cursor.execute("""INSERT OR FAIL INTO user (username, email, password)
                         VALUES (:username, :email, :password)""", \
                         {'username':usr.username, 'email': usr.email, 'password': usr.password})

def query_user(key, value):
    """ queries for the specific user from the database """
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute(f"SELECT id, username, email, password,\
                                 profile_image FROM user WHERE {key}= ?",(value,)).fetchone()
        
    return check

def query_user_login(username):
    """ queries for the specific user from the database """
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute(f"SELECT id, username, email, password,cash_balance,\
                                 profile_image, current_value, time\
                                 FROM user WHERE username= ?",(username,)).fetchone()        
    return check

def query_cash(user_id):
    """queries for cash balance for the user"""
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute(f"SELECT  cash_balance FROM user WHERE id= ?",(user_id,)).fetchone()

    return check


def update_user(user_id,key,value=None):
    """ update the user details in the database """
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor.execute(f"UPDATE OR ROLLBACK user SET {key} = :value WHERE id = :id",
                         {"value":value, "id":user_id})


def del_user(usr):
    """ delete the user details from the database"""
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM user WHERE id = :id", {"id":usr.id})

def create_transaction_table():
    """ creates table in the database"""
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        cursor.execute(""" CREATE TABLE IF NOT EXISTS transaction_record ( 
                            order_id INTEGER PRIMARY KEY ,
                            user_id INTEGER NOT NULL DEFAULT 0 ,
                            company_symbol TEXT NOT NULL DEFAULT "NA" ,
                            company_name TEXT NOT NULL DEFAULT "NOT APPLICABLE"  ,
                            share_price REAL NOT NULL DEFAULT 0.0,
                            quantity INTEGER NOT NULL DEFAULT 0,
                            total_cost REAL NOT NULL DEFAULT 0.0,
                            transaction_type CHAR(4) CHECK( 
                            transaction_type IN ("BUY","SELL","NA", "ADD","REDEEM") )  NOT NULL DEFAULT "NA",
                            transaction_time DATETIME DEFAULT (DATETIME('now', 'localtime')),
                            FOREIGN KEY (user_id) REFERENCES user(id))
                            """)                


def Transaction_db(trans, user_id, cash, current_value,portf=None, portf_status=None):
    """ insert transaction details into the transaction_record table in the database
        updates the cash balance in user table in the database
        insert new shares details or update existing share details
        into the portfolio_records table in the database"""

    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor.execute("""INSERT  INTO transaction_record ( user_id, company_symbol, company_name, share_price, 
                        quantity, total_cost, transaction_type)
                        VALUES (:user_id, :company_symbol, :company_name, :share_price, :quantity, 
                        :total_cost,  :transaction_type )""", \
                        {'user_id':trans.user_id, 'company_symbol':trans.company_symbol, \
                        'company_name':trans.company_name, 'share_price':trans.share_price, \
                        'quantity':trans.quantity, 'total_cost':trans.total_cost, \
                        'transaction_type':trans.transaction_type})
        
        cursor.execute("""UPDATE  user SET cash_balance = :cash_balance, current_value = :current_value
                        WHERE id = :id""", {"id":user_id, 'cash_balance':cash, 'current_value':current_value})

        # if share based transaction then portfolio needs to be updated or inserted with values
        if portf:
            if portf_status == "update":
                # when user sells all his shares then first update the share_owned in database 
                # to 0 when share_owned is 0 the remove the share from the portfolio
                cursor.execute("""UPDATE portfolio_records SET share_owned = :share_owned, 
                                current_price = :current_price, current_value = :current_value
                                WHERE user_id = :user_id AND company_symbol = :company_symbol """, \
                                {"user_id":portf.user_id, 'share_owned':portf.share_owned, 'company_symbol':portf.company_symbol,
                                "current_price":portf.current_price, "current_value":portf.current_value})
                
                if portf.share_owned == 0:
                    cursor.execute("""DELETE FROM portfolio_records WHERE user_id = :user_id  
                                    AND  share_owned = :share_owned """, \
                                    {'user_id':portf.user_id, 'share_owned':portf.share_owned})


            elif portf_status == "insert":
                cursor.execute("""INSERT  INTO portfolio_records ( user_id, company_symbol, company_name, 
                                    share_owned,current_price,current_value ) VALUEs (:user_id, :company_symbol, :company_name, 
                                    :share_owned,:current_price,:current_value)""", \
                                    {'user_id':portf.user_id, 'company_symbol':portf.company_symbol, 
                                    'company_name':portf.company_name, 'share_owned':portf.share_owned, 
                                    'current_price':portf.current_price, 'current_value':portf.current_value })



def query_latest_transaction(user_id):
    """ queries for the specific user from the database """
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute("""SELECT share_id, user_id, company_symbol, company_name, share_price, 
                                quantity, total_cost, transaction_type, transaction_time
                                FROM transaction_record WHERE user_id = (SELECT MAX(share_id) 
                                FROM transaction_record WHERE user_id = ?)""",(user_id,)).fetchone()
       
    return check

def query_transaction(user_id):
    """ queries for the specific user from the database """
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute("""SELECT share_id, company_symbol, company_name, share_price, 
                                quantity, total_cost, transaction_type, transaction_time
                                FROM transaction_record WHERE user_id = ? ORDER BY transaction_time DESC""",(user_id,)).fetchall()

    return check


def query_search_transaction(user_id=1,key="user_id",value=1,start="1990-01-01", end="2030-01-01"):
    """ queries for the specific user from the database 
        set arbitrary long range of dates in order to always show all the data 
        if not specifically asked for specific date range"""
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute(f"SELECT share_id, company_symbol, company_name, share_price,\
                                quantity, total_cost, transaction_type, transaction_time \
                                FROM transaction_record WHERE user_id = ? AND {key} LIKE ? \
                                AND transaction_time BETWEEN ? AND ? ORDER BY transaction_time DESC ",\
                                (user_id, value, start, end)).fetchall()

    return check

def query_portfolio_table(user_id=1,key="user_id", value=1):
    """ queries portfolio for the specific user from the database for search feature in the portfolio table"""
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute(f"SELECT share_id, company_symbol, company_name, share_owned, current_price, current_value \
                                FROM portfolio_records WHERE user_id = ? AND {key} LIKE ? ORDER BY share_owned DESC ",(user_id,value)).fetchall()
    return check


def query_invested_value(user_id):
    """ queries total cost of the shares for the specific user from the database """
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute("""SELECT SUM(total_cost) FROM transaction_record WHERE user_id = ? AND 
                                (transaction_type = 'BUY' OR transaction_type = 'SELL')""",(user_id,)).fetchone()
    return check

def create_portfolio():
    """create a database to store all the portfolio details"""
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute(""" CREATE TABLE IF NOT EXISTS portfolio_records 
                                    (
                                        share_id INTEGER PRIMARY KEY,
                                        user_id INTEGER NOT NULL DEFAULT 0 ,
                                        company_symbol TEXT  DEFAULT 'NA',
                                        company_name TEXT DEFAULT 'NOT APPLICABLE',
                                        share_owned INTEGER DEFAULT 0,
                                        current_price INTEGER DEFAULT 0,
                                        current_value INTEGER DEFAULT 0,
                                        FOREIGN KEY (user_id) REFERENCES user(id)
                                    )
                                """)
def query_portfolio(portf):
    """ queries portfolio for the specific user from the database """
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute("""SELECT share_id, user_id, company_symbol, company_name, share_owned
                                FROM portfolio_records WHERE user_id = ? AND company_symbol = ?""",\
                                (portf.user_id,portf.company_symbol)).fetchone()
    return check

def query_portfolio_all(user_id):
    """ queries portfolio for the specific user from the database """
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute("""SELECT share_id, company_symbol, company_name, share_owned, current_price, current_value
                                FROM portfolio_records WHERE user_id = ? ORDER BY share_owned DESC """,\
                                (user_id,)).fetchall()
    return check



def query_portfolio_shares(user_id):
    """ queries portfolio for the specific user from the database """
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor = conn.cursor()
        check = cursor.execute("""SELECT SUM(share_owned) FROM portfolio_records
                                  WHERE user_id = ? """,(user_id,)).fetchone()
    return check




def update_portfolio_latest(user_id,share_list):
    """update the share_owned by the user in the portfolio"""
    with closing(connect("model.db")) as conn, conn, closing(conn.cursor()) as cursor:
        cursor.execute("""UPDATE OR IGNORE portfolio_records SET current_price = :current_price,
                        current_value = :current_value WHERE user_id = :user_id AND share_id =:share_id""", \
                        {"user_id":user_id, 'current_price':share_list[1], 
                        'current_value':share_list[2], 'share_id':share_list[0]})


# create a table for user, transaction history and portfolio record
create_user()

create_transaction_table()

create_portfolio()




