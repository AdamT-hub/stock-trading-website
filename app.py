import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash
import datetime

from helpers import apology, login_required, lookup, usd

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    """Show portfolio of stocks"""
    # Find the amount of shares a user has of a specific stock (with its symbol and makes sure it finds the accurate number of shares by adding and subtracting transactions of types "buy" and "sell")
    # (It also makes sure that through HAVING, the stock won't be returned if the sum is 0)
    # and return it to stocks
    if request.method == "GET":
        stocks = db.execute("SELECT stock, symbol, SUM(CASE WHEN transaction_type = 'buy' THEN shares WHEN transaction_type = 'sell' THEN -1 * shares END) AS total_shares"
                            " FROM transactions"
                            " WHERE user_id = (?)"
                            " GROUP BY stock, symbol"
                            " HAVING SUM(CASE WHEN transaction_type = 'buy' THEN shares WHEN transaction_type = 'sell' THEN -1 * shares END) > 0", session["user_id"])
        # Create the stocks_price and total_value_list for later use
        stocks_price = []
        total_value_list = []
        # Loop through each dict in stocks, find the current price for the stock, and append it to stocks_price
        for i in range(len(stocks)):
            current_stock = lookup(stocks[i]["symbol"])
            stocks_price.append(current_stock["price"])
        # Loop through each item in the stocks_price list, find the total_value of that holding, and append that total value to total_value_list
        for j in range(len(stocks_price)):
            total_value = stocks_price[j] * stocks[j]["total_shares"]
            total_value_list.append(total_value)

        # Find the amount of cash the user has and find the grand total
        cash = db.execute("SELECT cash FROM users WHERE id = (?)", session["user_id"])
        grand_total = sum(total_value_list) + cash[0]["cash"]

        print(stocks_price)
        print(stocks)
        print(total_value_list)
        print(cash)
        print(grand_total)
        # Return a render_template with stocks, stocks_price, total_value_list, cash, and grand_total being used
        return render_template("index.html", stocks=stocks, stocks_price=stocks_price, total_value_list=total_value_list, cash=cash[0]["cash"], grand_total=grand_total)
    # Add Cash Function
    # If the user sent a POST request then check if the cash input is blank or invalid and if it is, then give an apology
    if request.method == "POST":
        cash = request.form.get("cash")
        if not cash:
            return apology("No cash value was given")
        float_cash = float(cash)
        if float_cash <= 0:
            return apology("Invalid cash value")
    # Update the user's cash by adding cash to float_cash
    db.execute("UPDATE users SET cash = cash + (?) WHERE id = (?)", float_cash, session["user_id"])
    # Redirect to the home page
    return redirect("/")


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""
    # Return the quote.html page if the user sent a GET request
    if request.method == "GET":
        return render_template("buy.html")

    # Check if the stock input is blank and if it is, then give an apology
    if request.method == "POST":
        stock = request.form.get("symbol")
        if not stock:
            return apology("No stock was given")
        # Check if the shares input is blank or invalid and if it is, then give an apology
        shares = request.form.get("shares")
        if not shares:
            return apology("No shares were given")
        try:
            int(shares)
        except ValueError:
            return apology("Invalid number of shares")
        if int(shares) <= 0:
            return apology("Invalid number of shares")

        # Look up the stock's details and return it to looked_up (If invalid stock then give an apology)
        looked_up = lookup(stock)
        if looked_up == None:
            return apology("Invalid stock")

        # Calculate the total cost of the purchase
        int_shares = int(shares)
        total_cost = int_shares * looked_up["price"]

        # See how much cash the user has and return it to cash_available
        cash_available = db.execute("SELECT cash FROM users WHERE id = (?)", session["user_id"])

        # Check if the user has enough cash for the purchase
        if cash_available[0]["cash"] < total_cost:
            return apology("Not enough cash available")

        # Updates the amount of cash the user has by the purchase cost
        db.execute("UPDATE users SET cash = cash - (?) WHERE id = (?)",
                   total_cost, session["user_id"])

        # Find's the user's username
        username = db.execute("SELECT username FROM users WHERE id = (?)", session["user_id"])

        # Inserts a transaction into the transactions table with a username, user_id, stock, symbol, shares, price, time, and transaction_type
        current_time = datetime.datetime.now()
        db.execute("INSERT INTO transactions (username, user_id, stock, symbol, shares, price, time, transaction_type) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   username[0]["username"], session["user_id"], looked_up["name"], stock, int_shares, total_cost, current_time, "buy")
    # Redirect to the home page
    return redirect("/")


@app.route("/history")
@login_required
def history():
    """Show history of transactions"""
    # Return the history.html page with transactions
    transactions = db.execute(
        "SELECT stock, symbol, price, shares, time, transaction_type FROM transactions WHERE user_id = (?)", session["user_id"])
    return render_template("history.html", transactions=transactions)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 403)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        # Query database for username
        rows = db.execute(
            "SELECT * FROM users WHERE username = ?", request.form.get("username")
        )

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]

        # Redirect user to home page
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote."""
    # Return the quote.html page if the user sent a GET request
    if request.method == "GET":
        return render_template("quote.html")

    # Check if the stock input is blank and if it is, then give an apology
    if request.method == "POST":
        stock = request.form.get("symbol")
        if not stock:
            return apology("No stock was given")

    # Look up the details of the stock and return it to looked_up, (If invalid stock then give an apology) then return the quoted.html page with the stock's information
        looked_up = lookup(stock)
        if looked_up == None:
            return apology("Invalid stock")
        return render_template("quoted.html", stock_name=looked_up["name"], stock_symbol=looked_up["symbol"], stock_price=looked_up["price"])


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""
    # Return the website if the user sent a GET request
    if request.method == "GET":
        return render_template("register.html")

    # Check if the username input is blank and if it is, then give an apology
    if request.method == "POST":
        username = request.form.get("username")
        if not username:
            return apology("No username found")
        # Check if the password input is blank and if it is, then give an apology
        password = request.form.get("password")
        if not password:
            return apology("No password found")
        # Check if the confirmation input is blank and if it is, then give an apology
        confirmation = request.form.get("confirmation")
        if not confirmation:
            return apology("No password confirmation found")
        # Check if the password is not equal to the confirmation and if it is, then give an apology
        if password != confirmation:
            return apology("Password and confirmation do not match")

        # Generate a hashed_password from the password and insert a new user into the users table (while checking as well if the username already exists)
        hashed_password = generate_password_hash(password)
        try:
            db.execute("INSERT INTO users (username, hash) VALUES (?, ?)",
                       username, hashed_password)
        except ValueError:
            return apology("Username already exists")

    # Redirect once registration is finished
    return redirect("/")


@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""
    # Return the sell.html page with stocks (Gets the symbols of stocks the user owns and checks if they actually own them with the HAVING SUM > 0 statement)
    # if the user sent a GET request
    # (CASE finds the accurate number of shares by adding and subtracting transactions of types "buy" and "sell")
    if request.method == "GET":
        stocks = db.execute("SELECT symbol"
                            " FROM transactions"
                            " WHERE user_id = (?)"
                            " GROUP BY symbol"
                            " HAVING SUM(CASE WHEN transaction_type = 'buy' THEN shares WHEN transaction_type = 'sell' THEN -1 * shares END) > 0", session["user_id"])
        return render_template("sell.html", stocks=stocks)
    # Set stocks_shares to the stocks and shares the user owns (through SUM and HAVING SUM > 0), and check if the stock input is blank and if it is, then give an apology
    # (CASE finds the accurate number of shares by adding and subtracting transactions of types "buy" and "sell")
    if request.method == "POST":
        stocks_shares = db.execute("SELECT symbol, SUM(CASE WHEN transaction_type = 'buy' THEN shares WHEN transaction_type = 'sell' THEN -1 * shares END) AS shares"
                                   " FROM transactions"
                                   " WHERE user_id = (?)"
                                   " GROUP BY symbol"
                                   " HAVING SUM(CASE WHEN transaction_type = 'buy' THEN shares WHEN transaction_type = 'sell' THEN -1 * shares END) > 0", session["user_id"])
        print(stocks_shares)
        stock = request.form.get("symbol")
        if not stock:
            return apology("No stock found")
        # Check if the shares input is blank or invalid (through try/except and int_shares) and if it is, then give an apology
        shares = request.form.get("shares")
        if not shares:
            return apology("No shares were given")
        try:
            int(shares)
        except ValueError:
            return apology("Invalid number of shares")
        int_shares = int(shares)
        if int_shares <= 0:
            return apology("Invalid number of shares")
        # Set stock_exists to False (For later use)
        stock_exists = False
        # Loop through each stock in stocks_shares and check if it's the stock input, and if it is, then set stock_exists to True
        # and proceed by checking if the user is wanting to sell to many shares, and if they are, then give an apology
        print(stocks_shares[0]["shares"])
        for i in range(len(stocks_shares)):
            if stocks_shares[i]["symbol"] == stock:
                stock_exists = True
                if int_shares > stocks_shares[i]["shares"]:
                    return apology("Shares not found in your account")
        # If after the loop stock_exists is still False, then give an apology
        if stock_exists == False:
            return apology("Stock not found in your account")
        # Select the user's cash and store it in user_money, then lookup the current price of the stock and proceed by calculating the total_value
        user_money = db.execute("SELECT cash FROM users WHERE id = (?)", session["user_id"])
        looked_up = lookup(stock)
        total_value = looked_up["price"] * int_shares
        # Update the user's cash by adding total_value to user_money and storing it in updated_money
        updated_money = user_money[0]["cash"] + total_value
        # Inserts a transaction into the transactions table with a username, user_id, stock, symbol, shares, price, time, and transaction_type
        # Finds the user's username and current_time,
        username = db.execute("SELECT username FROM users WHERE id = (?)", session["user_id"])
        current_time = datetime.datetime.now()
        # Update the user's actual cash with updated_money,
        db.execute("UPDATE users SET cash = (?) WHERE id = (?)", updated_money, session["user_id"])
        # Inserts a transaction into the transactions table with a username, user_id, stock, symbol, shares, price, time, and transaction_type
        db.execute("INSERT INTO transactions (username, user_id, stock, symbol, shares, price, time, transaction_type) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   username[0]["username"], session["user_id"], looked_up["name"], stock, int_shares, total_value, current_time, "sell")
        # Redirect to the home page
        return redirect("/")
