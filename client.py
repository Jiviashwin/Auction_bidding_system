import requests
import json
import sys
import uuid
from datetime import datetime

BASE_URL = 'http://127.0.0.1:5000/api'

class AuctioneerClient:
    @staticmethod
    def get_all_auctions():
        response = requests.get(f"{BASE_URL}/auctions")
        if response.status_code == 200:
            return response.json()
        return []
    
    @staticmethod
    def get_auction(auction_id):
        response = requests.get(f"{BASE_URL}/auctions/{auction_id}")
        if response.status_code == 200:
            return response.json()
        return None

class BuyerClient(AuctioneerClient):
    def __init__(self, buyer_id=None, name=None, email=None, password=None):
        self.buyer_id = buyer_id
        self.name = name
        self.email = email
        self.password = password
    
    def register(self):
        if not self.name or not self.email or not self.password:
            print("Name, email, and password are required")
            return False
        
        response = requests.post(f"{BASE_URL}/buyers", json={
            'name': self.name,
            'email': self.email,
            'password': self.password
        })
        
        data = response.json()
        if response.status_code == 201:
            self.buyer_id = data['buyer_id']
            print(f"Registration successful! Your buyer ID: {self.buyer_id}")
            return True
        else:
            print(f"Registration failed: {data.get('message', 'Unknown error')}")
            return False
    
    def place_bid(self, auction_id, bid_amount):
        if not self.buyer_id:
            print("You must register or provide a buyer ID first")
            return False
        
        response = requests.post(f"{BASE_URL}/place_bid", json={
            'buyer_id': self.buyer_id,
            'auction_id': auction_id,
            'bid_amount': bid_amount
        })
        
        data = response.json()
        if response.status_code == 200:
            print("Bid placed successfully!")
            return True
        else:
            print(f"Bid failed: {data.get('message', 'Unknown error')}")
            return False
    
    def view_auctions(self):
        auctions = self.get_all_auctions()
        if not auctions:
            print("No auctions available")
            return []
        
        print("\nAvailable Auctions:")
        print("-" * 80)
        print(f"{'ID':<36} | {'Item':<20} | {'Current Price':<15} | {'Status':<10}")
        print("-" * 80)
        
        for auction in auctions:
            print(f"{auction['auction_id']:<36} | {auction['item_name']:<20} | ${auction['current_price']:<14} | {auction['status']:<10}")
        
        return auctions

class SellerClient(AuctioneerClient):
    def __init__(self, seller_id=None, name=None, email=None, password=None):
        self.seller_id = seller_id
        self.name = name
        self.email = email
        self.password = password
    
    def register(self):
        if not self.name or not self.email or not self.password:
            print("Name, email, and password are required")
            return False
        
        response = requests.post(f"{BASE_URL}/sellers", json={
            'name': self.name,
            'email': self.email,
            'password': self.password
        })
        
        data = response.json()
        if response.status_code == 201:
            self.seller_id = data['seller_id']
            print(f"Registration successful! Your seller ID: {self.seller_id}")
            return True
        else:
            print(f"Registration failed: {data.get('message', 'Unknown error')}")
            return False
    
    def create_auction(self, item_name, starting_price, end_time, description="", image_url=""):
        if not self.seller_id:
            print("You must register or provide a seller ID first")
            return False
        
        response = requests.post(f"{BASE_URL}/create_auction", json={
            'seller_id': self.seller_id,
            'item_name': item_name,
            'starting_price': starting_price,
            'end_time': end_time,
            'description': description,
            'image_url': image_url
        })
        
        data = response.json()
        if response.status_code == 200:
            print(f"Auction created successfully! Auction ID: {data['auction_id']}")
            return data['auction_id']
        else:
            print(f"Auction creation failed: {data.get('message', 'Unknown error')}")
            return False
    
    def end_auction(self, auction_id):
        if not self.seller_id:
            print("You must register or provide a seller ID first")
            return False
        
        response = requests.post(f"{BASE_URL}/end_auction", json={
            'seller_id': self.seller_id,
            'auction_id': auction_id
        })
        
        data = response.json()
        if response.status_code == 200:
            print("Auction ended successfully!")
            return True
        else:
            print(f"Failed to end auction: {data.get('message', 'Unknown error')}")
            return False
    
    def view_auctions(self):
        auctions = self.get_all_auctions()
        if not auctions:
            print("No auctions available")
            return []
        
        print("\nAvailable Auctions:")
        print("-" * 80)
        print(f"{'ID':<36} | {'Item':<20} | {'Current Price':<15} | {'Status':<10}")
        print("-" * 80)
        
        for auction in auctions:
            print(f"{auction['auction_id']:<36} | {auction['item_name']:<20} | ${auction['current_price']:<14} | {auction['status']:<10}")
        
        return auctions

def buyer_menu():
    buyer = BuyerClient()
    
    while True:
        print("\n--- Buyer Menu ---")
        print("1. Register")
        print("2. View Auctions")
        print("3. Place Bid")
        print("4. Exit")
        
        choice = input("Enter your choice (1-4): ")
        
        if choice == '1':
            buyer.name = input("Enter your name: ")
            buyer.email = input("Enter your email: ")
            buyer.password = input("Enter your password: ")
            buyer.register()
        
        elif choice == '2':
            buyer.view_auctions()
        
        elif choice == '3':
            if not buyer.buyer_id:
                print("You need to register first or provide your buyer ID")
                buyer_id = input("Enter your buyer ID (or press Enter to register): ")
                if buyer_id:
                    buyer.buyer_id = buyer_id
                else:
                    continue
            
            auctions = buyer.view_auctions()
            if not auctions:
                continue
            
            auction_id = input("Enter the auction ID you want to bid on: ")
            bid_amount = input("Enter your bid amount: ")
            
            try:
                bid_amount = float(bid_amount)
                buyer.place_bid(auction_id, bid_amount)
            except ValueError:
                print("Invalid bid amount. Please enter a number.")
        
        elif choice == '4':
            print("Exiting buyer menu...")
            break
        
        else:
            print("Invalid choice. Please try again.")

def seller_menu():
    seller = SellerClient()
    
    while True:
        print("\n--- Seller Menu ---")
        print("1. Register")
        print("2. Create Auction")
        print("3. View Auctions")
        print("4. End Auction")
        print("5. Exit")
        
        choice = input("Enter your choice (1-5): ")
        
        if choice == '1':
            seller.name = input("Enter your name: ")
            seller.email = input("Enter your email: ")
            seller.password = input("Enter your password: ")
            seller.register()
        
        elif choice == '2':
            if not seller.seller_id:
                print("You need to register first or provide your seller ID")
                seller_id = input("Enter your seller ID (or press Enter to register): ")
                if seller_id:
                    seller.seller_id = seller_id
                else:
                    continue
            
            item_name = input("Enter item name: ")
            starting_price = input("Enter starting price: ")
            end_time = input("Enter end time (YYYY-MM-DD HH:MM): ")
            description = input("Enter item description (optional): ")
            image_url = input("Enter image URL (optional): ")
            
            try:
                starting_price = float(starting_price)
                seller.create_auction(item_name, starting_price, end_time, description, image_url)
            except ValueError:
                print("Invalid starting price. Please enter a number.")
        
        elif choice == '3':
            seller.view_auctions()
        
        elif choice == '4':
            if not seller.seller_id:
                print("You need to register first or provide your seller ID")
                seller_id = input("Enter your seller ID (or press Enter to register): ")
                if seller_id:
                    seller.seller_id = seller_id
                else:
                    continue
            
            auctions = seller.view_auctions()
            if not auctions:
                continue
            
            auction_id = input("Enter the auction ID you want to end: ")
            seller.end_auction(auction_id)
        
        elif choice == '5':
            print("Exiting seller menu...")
            break
        
        else:
            print("Invalid choice. Please try again.")

def main():
    while True:
        print("\n=== Auction System Client ===")
        print("1. Buyer Interface")
        print("2. Seller Interface")
        print("3. Exit")
        
        choice = input("Enter your choice (1-3): ")
        
        if choice == '1':
            buyer_menu()
        elif choice == '2':
            seller_menu()
        elif choice == '3':
            print("Exiting program...")
            sys.exit(0)
        else:
            print("Invalid choice. Please try again.")

if __name__ == "__main__":
    main()