import os
import requests
import json
from datetime import datetime, timedelta
import random
import base64

class RealFlightTools:
    def __init__(self):
        self.amadeus_key = os.getenv('AMADEUS_API_KEY')
        self.amadeus_secret = os.getenv('AMADEUS_API_SECRET')
        self.access_token = None
        self.token_expiry = None
        self.bookings = []
        self.booking_counter = 1

    def _get_access_token(self):
        """Get Amadeus API access token"""
        try:
            # Check if token is still valid
            if self.access_token and self.token_expiry and datetime.now() < self.token_expiry:
                return self.access_token

            # Encode credentials
            credentials = base64.b64encode(
                f"{self.amadeus_key}:{self.amadeus_secret}".encode()
            ).decode()

            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
                'Authorization': f'Basic {credentials}'
            }

            data = 'grant_type=client_credentials'

            response = requests.post(
                'https://test.api.amadeus.com/v1/security/oauth2/token',
                headers=headers,
                data=data,
                timeout=10
            )

            if response.status_code == 200:
                token_data = response.json()
                self.access_token = token_data['access_token']
                # Token expires in 30 minutes, set expiry at 25 minutes for safety
                self.token_expiry = datetime.now() + timedelta(minutes=25)
                print("✅ Amadeus token obtained successfully")
                return self.access_token
            else:
                print(f"❌ Token error: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"❌ Token generation failed: {e}")
            return None

    def _get_airport_code(self, city_name: str):
        """Get IATA code for city using Amadeus API"""
        try:
            token = self._get_access_token()
            if not token:
                return city_name.upper()[:3]  # Fallback

            params = {
                'keyword': city_name,
                'subType': 'AIRPORT,CITY',
                'page[limit]': 1
            }

            headers = {'Authorization': f'Bearer {token}'}

            response = requests.get(
                'https://test.api.amadeus.com/v1/reference-data/locations',
                params=params,
                headers=headers,
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                if data.get('data') and len(data['data']) > 0:
                    return data['data'][0]['iataCode']
            return city_name.upper()[:3]  # Fallback

        except Exception as e:
            print(f"❌ Airport code lookup failed: {e}")
            return city_name.upper()[:3]

    def search_flights_amadeus(self, origin: str, destination: str, date: str, passengers: int = 1):
        """Search flights using Amadeus API"""
        try:
            token = self._get_access_token()
            if not token:
                return self._get_mock_flights(origin, destination, date)

            # Convert city names to IATA codes
            origin_code = self._get_airport_code(origin)
            dest_code = self._get_airport_code(destination)

            print(f"🔍 Searching flights: {origin_code} → {dest_code} on {date}")

            params = {
                'originLocationCode': origin_code,
                'destinationLocationCode': dest_code,
                'departureDate': date,
                'adults': passengers,
                'currencyCode': 'USD',
                'max': 6  # Limit results
            }

            headers = {
                'Authorization': f'Bearer {token}'
            }

            response = requests.get(
                'https://test.api.amadeus.com/v2/shopping/flight-offers',
                params=params,
                headers=headers,
                timeout=15
            )

            if response.status_code == 200:
                data = response.json()
                flights = self._format_amadeus_flights(data.get('data', []))
                print(f"✅ Found {len(flights)} flights via Amadeus API")
                return flights
            else:
                print(f"❌ Amadeus API error: {response.status_code} - {response.text}")
                return self._get_mock_flights(origin, destination, date)

        except Exception as e:
            print(f"❌ Amadeus search failed: {e}")
            return self._get_mock_flights(origin, destination, date)

    def _format_amadeus_flights(self, flights_data):
        """Format Amadeus API response"""
        formatted_flights = []

        for i, flight in enumerate(flights_data):
            try:
                # Extract flight segments
                itineraries = flight['itineraries']
                segments = itineraries[0]['segments']
                first_segment = segments[0]
                last_segment = segments[-1]

                # Get airline info
                airline_code = first_segment['carrierCode']
                airline_name = self._get_airline_name(airline_code)

                # Get price
                price = float(flight['price']['total'])

                # Calculate duration
                duration = itineraries[0]['duration']

                formatted_flight = {
                    'id': f"FL{i+1:03d}",
                    'flight_number': f"{airline_code}{first_segment['number']}",
                    'airline': airline_name,
                    'origin': first_segment['departure']['iataCode'],
                    'destination': last_segment['arrival']['iataCode'],
                    'departure_time': first_segment['departure']['at'],
                    'arrival_time': last_segment['arrival']['at'],
                    'price': price,
                    'seats_available': 9,  # Amadeus doesn't provide seat count in basic API
                    'duration': duration.replace('PT', '').lower(),
                    'stops': len(segments) - 1,
                    'class': flight['travelerPricings'][0]['fareOption']
                }
                formatted_flights.append(formatted_flight)
            except Exception as e:
                print(f"❌ Error formatting flight {i}: {e}")
                continue

        return formatted_flights

    def _get_airline_name(self, airline_code: str):
        """Convert airline code to full name"""
        airlines = {
            'AI': 'Air India', '6E': 'IndiGo', 'SG': 'SpiceJet',
            'UK': 'Vistara', 'AK': 'AirAsia', 'EK': 'Emirates',
            'AA': 'American Airlines', 'DL': 'Delta Air Lines', 
            'UA': 'United Airlines', 'LH': 'Lufthansa',
            'BA': 'British Airways', 'AF': 'Air France'
        }
        return airlines.get(airline_code, airline_code)

    def _get_mock_flights(self, origin: str, destination: str, date: str):
        """Fallback mock data when API fails"""
        airlines = [
            {"name": "Air India", "code": "AI", "base_price": 299},
            {"name": "IndiGo", "code": "6E", "base_price": 189},
            {"name": "SpiceJet", "code": "SG", "base_price": 159},
            {"name": "Vistara", "code": "UK", "base_price": 349},
        ]

        flights = []
        base_time = datetime.strptime(date, '%Y-%m-%d')

        for i, airline in enumerate(airlines):
            departure_time = base_time.replace(hour=6 + i*3, minute=0)
            arrival_time = departure_time + timedelta(hours=random.randint(1, 3))

            flight = {
                'id': f"FL{i+1:03d}",
                'flight_number': f"{airline['code']}{1000 + i}",
                'airline': airline['name'],
                'origin': origin.upper(),
                'destination': destination.upper(),
                'departure_time': departure_time.isoformat(),
                'arrival_time': arrival_time.isoformat(),
                'price': airline['base_price'] + random.randint(0, 100),
                'seats_available': random.randint(5, 50),
                'duration': f"{random.randint(1, 3)}h{random.randint(0, 59):02d}m",
                'stops': 0,
                'class': 'Economy'
            }
            flights.append(flight)

        print(f"🔄 Using mock data: {len(flights)} flights")
        return flights

    def search_flights(self, origin: str, destination: str, date: str, passengers: int = 1) -> str:
        """Main flight search function"""
        try:
            flights = self.search_flights_amadeus(origin, destination, date, passengers)

            if not flights:
                return "❌ No flights found for your search criteria. Please try different dates or routes."

            return self._format_flights_response(flights, origin, destination, date)

        except Exception as e:
            print(f"❌ Search error: {e}")
            return f"❌ Search failed: {str(e)}"

    def search_flights_sync(self, origin: str, destination: str, date: str, passengers: int = 1) -> str:
        """Alias for compatibility"""
        return self.search_flights(origin, destination, date, passengers)

    def _format_flights_response(self, flights, origin: str, destination: str, date: str) -> str:
        """Format flights into readable response"""
        response = f"✈️ Found {len(flights)} flights from {origin.upper()} to {destination.upper()} on {date}:\n\n"

        for i, flight in enumerate(flights, 1):
            # Format times
            dep_time = datetime.fromisoformat(flight['departure_time'].replace('Z', '+00:00')).strftime('%H:%M')
            arr_time = datetime.fromisoformat(flight['arrival_time'].replace('Z', '+00:00')).strftime('%H:%M')

            response += f"{i}. **{flight['airline']} {flight['flight_number']}**\n"
            response += f"   🕒 {dep_time} → {arr_time} ({flight['duration']})\n"
            response += f"   💰 ${flight['price']} • 🪑 {flight['seats_available']} seats\n"
            response += f"   🛑 {flight['stops']} stops • {flight['class']}\n"
            response += f"   🆔 Flight ID: {flight['id']}\n\n"

        response += "To book a flight, reply with: 'Book [Flight ID] for [Passenger Name] - [email@example.com]'"
        return response

    def book_flight(self, flight_id: str, passenger_name: str, passenger_email: str) -> str:
        """Book a flight (simulated)"""
        try:
            booking_id = f"BK{self.booking_counter:06d}"
            self.booking_counter += 1

            booking = {
                'booking_id': booking_id,
                'flight_id': flight_id,
                'passenger_name': passenger_name,
                'passenger_email': passenger_email,
                'status': 'confirmed',
                'booking_time': datetime.now().isoformat(),
                'total_amount': 350.00,
                'currency': 'USD'
            }

            self.bookings.append(booking)

            return f"""
✅ **FLIGHT BOOKING CONFIRMED!**

📋 **Booking Details:**
• Booking Reference: {booking_id}
• Passenger: {passenger_name}
• Email: {passenger_email}
• Flight: {flight_id}
• Status: CONFIRMED
• Amount: $350.00 USD

📧 E-ticket will be sent to your email.
Safe travels! ✈️
"""

        except Exception as e:
            return f"❌ Booking failed: {str(e)}"

    def get_booking_status(self, booking_id: str) -> str:
        """Check booking status"""
        booking = next((b for b in self.bookings if b['booking_id'] == booking_id), None)
        if not booking:
            return f"❌ Booking {booking_id} not found."

        return f"""
📋 **Booking Status for {booking_id}**

👤 Passenger: {booking['passenger_name']}
📧 Email: {booking['passenger_email']}
✈️ Flight: {booking['flight_id']}
✅ Status: {booking['status'].upper()}
"""

    def cancel_booking(self, booking_id: str) -> str:
        """Cancel a booking"""
        booking = next((b for b in self.bookings if b['booking_id'] == booking_id), None)
        if not booking:
            return f"❌ Booking {booking_id} not found."

        booking['status'] = 'cancelled'
        return f"✅ Booking {booking_id} has been cancelled."

# Create global instance
flight_tools = RealFlightTools()