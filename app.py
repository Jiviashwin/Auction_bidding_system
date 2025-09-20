from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from flask_socketio import SocketIO, emit
import csv
import os
import uuid
from datetime import datetime
import json
from functools import wraps

app = Flask(__name__)
app.secret_key = 'auction_system_secret_key'
socketio = SocketIO(app)

# Ensure CSV files exist
def ensure_csv_files():
    csv_files = {
        'auctions.csv': ['auction_id', 'item_name', 'seller_id', 'starting_price', 'current_price', 'highest_bidder', 'end_time', 'status', 'description', 'image_url'],
        'buyers.csv': ['buyer_id', 'name', 'email', 'password', 'balance'],
        'sellers.csv': ['seller_id', 'name', 'email', 'password', 'items']
    }
    
    for file_name, headers in csv_files.items():
        if not os.path.exists(file_name):
            with open(file_name, 'w', newline='') as file:
                writer = csv.writer(file)
                writer.writerow(headers)

ensure_csv_files()

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# CSV Data Access Layer
class DataAccess:
    @staticmethod
    def read_csv(file_name):
        data = []
        with open(file_name, 'r', newline='') as file:
            reader = csv.DictReader(file)
            for row in reader:
                data.append(row)
        return data
    
    @staticmethod
    def write_csv(file_name, data, headers):
        with open(file_name, 'w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=headers)
            writer.writeheader()
            writer.writerows(data)
    
    @staticmethod
    def append_csv(file_name, row, headers):
        # Check if file exists and is empty
        file_exists = os.path.exists(file_name)
        file_empty = file_exists and os.path.getsize(file_name) == 0
        
        with open(file_name, 'a', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=headers)
            if not file_exists or file_empty:
                writer.writeheader()
            writer.writerow(row)

# Base Auctioneer Client
class AuctioneerClient:
    @staticmethod
    def get_all_auctions():
        return DataAccess.read_csv('auctions.csv')
    
    @staticmethod
    def get_auction(auction_id):
        auctions = DataAccess.read_csv('auctions.csv')
        for auction in auctions:
            if auction['auction_id'] == auction_id:
                return auction
        return None
    
    @staticmethod
    def get_user_by_email(email, user_type='buyer'):
        file_name = 'buyers.csv' if user_type == 'buyer' else 'sellers.csv'
        users = DataAccess.read_csv(file_name)
        for user in users:
            if user['email'] == email:
                return user
        return None
    
    @staticmethod
    def get_user_by_id(user_id, user_type='buyer'):
        file_name = 'buyers.csv' if user_type == 'buyer' else 'sellers.csv'
        users = DataAccess.read_csv(file_name)
        for user in users:
            id_field = 'buyer_id' if user_type == 'buyer' else 'seller_id'
            if user[id_field] == user_id:
                return user
        return None

# Buyer Client
class BuyerClient(AuctioneerClient):
    def __init__(self, buyer_id=None, name=None, email=None, password=None, balance=1000):
        self.buyer_id = buyer_id
        self.name = name
        self.email = email
        self.password = password
        self.balance = balance
    
    def register(self):
        # Check if buyer already exists
        if self.get_user_by_email(self.email, 'buyer'):
            return False, "Email already registered"
        
        # Add new buyer
        buyer_id = str(uuid.uuid4())
        new_buyer = {
            'buyer_id': buyer_id,
            'name': self.name,
            'email': self.email,
            'password': self.password,  # In a real app, hash this password
            'balance': self.balance
        }
        
        headers = ['buyer_id', 'name', 'email', 'password', 'balance']
        DataAccess.append_csv('buyers.csv', new_buyer, headers)
        return True, buyer_id
    
    def place_bid(self, auction_id, bid_amount):
        # Get the auction
        auction = self.get_auction(auction_id)
        if not auction:
            return False, "Auction not found"
        
        # Check if auction is active
        if auction['status'] != 'active':
            return False, "Auction is not active"
        
        # Check if bid is higher than current price
        if float(bid_amount) <= float(auction['current_price']):
            return False, "Bid must be higher than current price"
        
        # Check if buyer has enough balance
        buyer = self.get_user_by_id(self.buyer_id, 'buyer')
        if float(buyer['balance']) < float(bid_amount):
            return False, "Insufficient balance"
        
        # Update auction with new bid
        auctions = self.get_all_auctions()
        headers = ['auction_id', 'item_name', 'seller_id', 'starting_price', 
                  'current_price', 'highest_bidder', 'end_time', 'status', 'description', 'image_url']
        
        for i, a in enumerate(auctions):
            if a['auction_id'] == auction_id:
                auctions[i]['current_price'] = str(bid_amount)
                auctions[i]['highest_bidder'] = self.buyer_id
                break
        
        DataAccess.write_csv('auctions.csv', auctions, headers)
        
        # Emit socket event for real-time updates
        socketio.emit('bid_update', {
            'auction_id': auction_id,
            'new_price': bid_amount,
            'bidder_name': self.name
        })
        
        return True, "Bid placed successfully"

# Seller Client
class SellerClient(AuctioneerClient):
    def __init__(self, seller_id=None, name=None, email=None, password=None, items=None):
        self.seller_id = seller_id
        self.name = name
        self.email = email
        self.password = password
        self.items = items or []
    
    def register(self):
        # Check if seller already exists
        if self.get_user_by_email(self.email, 'seller'):
            return False, "Email already registered"
        
        # Add new seller
        seller_id = str(uuid.uuid4())
        new_seller = {
            'seller_id': seller_id,
            'name': self.name,
            'email': self.email,
            'password': self.password, 
            'items': json.dumps(self.items)
        }
        
        headers = ['seller_id', 'name', 'email', 'password', 'items']
        DataAccess.append_csv('sellers.csv', new_seller, headers)
        return True, seller_id
    
    def create_auction(self, item_name, starting_price, end_time, description="", image_url=""):
        auction_id = str(uuid.uuid4())
        new_auction = {
            'auction_id': auction_id,
            'item_name': item_name,
            'seller_id': self.seller_id,
            'starting_price': starting_price,
            'current_price': starting_price,
            'highest_bidder': '',
            'end_time': end_time,
            'status': 'active',
            'description': description,
            'image_url': image_url
        }
        
        headers = ['auction_id', 'item_name', 'seller_id', 'starting_price', 
                  'current_price', 'highest_bidder', 'end_time', 'status', 'description', 'image_url']
        DataAccess.append_csv('auctions.csv', new_auction, headers)
        
        # Update seller's items
        sellers = DataAccess.read_csv('sellers.csv')
        seller_headers = ['seller_id', 'name', 'email', 'password', 'items']
        
        for i, seller in enumerate(sellers):
            if seller['seller_id'] == self.seller_id:
                items = json.loads(seller['items']) if seller['items'] else []
                items.append(item_name)
                sellers[i]['items'] = json.dumps(items)
                break
        
        DataAccess.write_csv('sellers.csv', sellers, seller_headers)
        
        socketio.emit('new_auction', {
            'auction_id': auction_id,
            'item_name': item_name,
            'starting_price': starting_price,
            'seller_name': self.name
        })
        
        return auction_id
    
    def end_auction(self, auction_id):
        auctions = self.get_all_auctions()
        headers = ['auction_id', 'item_name', 'seller_id', 'starting_price', 
                  'current_price', 'highest_bidder', 'end_time', 'status', 'description', 'image_url']
        
        for i, auction in enumerate(auctions):
            if auction['auction_id'] == auction_id:
                if auction['seller_id'] != self.seller_id:
                    return False, "You can only end your own auctions"
                
                auctions[i]['status'] = 'completed'
                DataAccess.write_csv('auctions.csv', auctions, headers)
                
                # Emit socket event for real-time updates
                socketio.emit('auction_ended', {
                    'auction_id': auction_id,
                    'item_name': auction['item_name'],
                    'final_price': auction['current_price'],
                    'winner': auction['highest_bidder']
                })
                
                return True, "Auction ended successfully"
        
        return False, "Auction not found"

# Routes
@app.route('/')
def home():
    auctions = AuctioneerClient.get_all_auctions()
    return render_template('index.html', auctions=auctions)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user_type = request.form.get('user_type')
        
        # Check if user exists
        user = AuctioneerClient.get_user_by_email(email, user_type)
        
        if user and user['password'] == password:  # In a real app, verify hashed password
            session['user_id'] = user['buyer_id'] if user_type == 'buyer' else user['seller_id']
            session['user_type'] = user_type
            session['user_name'] = user['name']
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password', 'danger')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        user_type = request.form.get('user_type')
        
        if user_type == 'buyer':
            client = BuyerClient(name=name, email=email, password=password)
            success, result = client.register()
        else:
            client = SellerClient(name=name, email=email, password=password)
            success, result = client.register()
        
        if success:
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        else:
            flash(f'Registration failed: {result}', 'danger')
    
    return render_template('register.html')

@app.route('/dashboard')
@login_required
def dashboard():
    user_id = session['user_id']
    user_type = session['user_type']

    if user_type == 'buyer':
        user = AuctioneerClient.get_user_by_id(user_id, 'buyer')
        auctions = AuctioneerClient.get_all_auctions()

        # Filter auctions where user is the highest bidder
        my_bids = [a for a in auctions if a.get('highest_bidder') == user_id]

        return render_template(
            'buyer_dashboard.html',
            user=user,
            auctions=auctions,
            my_bids=my_bids
        )
    elif user_type == 'seller':
        user = AuctioneerClient.get_user_by_id(user_id, 'seller')
        auctions = AuctioneerClient.get_all_auctions()

        # Filter auctions created by this seller
        my_auctions = [a for a in auctions if a.get('seller_id') == user_id]

        return render_template(
            'seller_dashboard.html',
            user=user,
            my_auctions=my_auctions
        )
    else:
        return "Invalid user type", 400

@app.route('/auction/<auction_id>')
def view_auction(auction_id):
    auction = AuctioneerClient.get_auction(auction_id)
    if not auction:
        flash('Auction not found', 'danger')
        return redirect(url_for('home'))
    
    seller = AuctioneerClient.get_user_by_id(auction['seller_id'], 'seller')
    highest_bidder = None
    if auction['highest_bidder']:
        highest_bidder = AuctioneerClient.get_user_by_id(auction['highest_bidder'], 'buyer')
    
    return render_template('auction_detail.html', auction=auction, seller=seller, highest_bidder=highest_bidder)

@app.route('/create_auction', methods=['GET', 'POST'])
@login_required
def create_auction():
    if session['user_type'] != 'seller':
        flash('Only sellers can create auctions', 'warning')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        item_name = request.form.get('item_name')
        starting_price = request.form.get('starting_price')
        end_time = request.form.get('end_time')
        description = request.form.get('description', '')
        image_url = request.form.get('image_url', '')
        
        seller = SellerClient(seller_id=session['user_id'], name=session['user_name'])
        auction_id = seller.create_auction(item_name, starting_price, end_time, description, image_url)
        
        flash('Auction created successfully!', 'success')
        return redirect(url_for('view_auction', auction_id=auction_id))
    
    return render_template('create_auction.html')

@app.route('/place_bid/<auction_id>', methods=['POST'])
@login_required
def place_bid(auction_id):
    if session['user_type'] != 'buyer':
        flash('Only buyers can place bids', 'warning')
        return redirect(url_for('view_auction', auction_id=auction_id))
    
    bid_amount = request.form.get('bid_amount')
    
    buyer = BuyerClient(buyer_id=session['user_id'], name=session['user_name'])
    success, message = buyer.place_bid(auction_id, bid_amount)
    
    if success:
        flash('Bid placed successfully!', 'success')
    else:
        flash(f'Bid failed: {message}', 'danger')
    
    return redirect(url_for('view_auction', auction_id=auction_id))

@app.route('/end_auction/<auction_id>', methods=['POST'])
@login_required
def end_auction(auction_id):
    if session['user_type'] != 'seller':
        flash('Only sellers can end auctions', 'warning')
        return redirect(url_for('view_auction', auction_id=auction_id))
    
    seller = SellerClient(seller_id=session['user_id'], name=session['user_name'])
    success, message = seller.end_auction(auction_id)
    
    if success:
        flash('Auction ended successfully!', 'success')
    else:
        flash(f'Failed to end auction: {message}', 'danger')
    
    return redirect(url_for('view_auction', auction_id=auction_id))

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('home'))

# API Routes
@app.route('/api/auctions', methods=['GET'])
def api_get_auctions():
    auctions = AuctioneerClient.get_all_auctions()
    return jsonify(auctions)

@app.route('/api/auctions/<auction_id>', methods=['GET'])
def api_get_auction(auction_id):
    auction = AuctioneerClient.get_auction(auction_id)
    if auction:
        return jsonify(auction)
    else:
        return jsonify({'error': 'Auction not found'}), 404

@app.route('/api/place_bid', methods=['POST'])
def api_place_bid():
    data = request.json
    buyer_id = data.get('buyer_id')
    auction_id = data.get('auction_id')
    bid_amount = data.get('bid_amount')
    
    buyer = BuyerClient(buyer_id=buyer_id)
    success, message = buyer.place_bid(auction_id, bid_amount)
    
    if success:
        return jsonify({'success': True, 'message': message})
    else:
        return jsonify({'success': False, 'message': message}), 400

@app.route('/api/create_auction', methods=['POST'])
def api_create_auction():
    data = request.json
    seller_id = data.get('seller_id')
    item_name = data.get('item_name')
    starting_price = data.get('starting_price')
    end_time = data.get('end_time')
    description = data.get('description', '')
    image_url = data.get('image_url', '')
    
    seller = SellerClient(seller_id=seller_id)
    auction_id = seller.create_auction(item_name, starting_price, end_time, description, image_url)
    
    return jsonify({'success': True, 'auction_id': auction_id})

# Socket.IO events
@socketio.on('connect')
def handle_connect():
    print('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

if __name__ == '__main__':
    socketio.run(app, debug=True)