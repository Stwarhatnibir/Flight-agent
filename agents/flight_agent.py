import re
from datetime import datetime, timedelta
from tools.real_flight_tools import flight_tools

class RealFlightAgent:
    def __init__(self):
        self.conversation_context = {}
        self.last_search_results = []
        self.conversation_state = "idle"  # idle, waiting_for_origin, waiting_for_destination, waiting_for_date, waiting_for_booking_details
        self.pending_booking = {}

    def extract_flight_search_params(self, user_input: str) -> dict:
        """Extract flight search parameters from user input"""
        user_input_lower = user_input.lower()
        
        params = {
            'origin': self.conversation_context.get('origin'),
            'destination': self.conversation_context.get('destination'),
            'date': self.conversation_context.get('date'),
            'passengers': self.conversation_context.get('passengers', 1)
        }
        
        # Extract origin and destination with better patterns
        from_match = re.search(r'from\s+([a-zA-Z\s]+?)(?:\s+to|\s+on|\s+for|$)', user_input_lower)
        to_match = re.search(r'to\s+([a-zA-Z\s]+?)(?:\s+from|\s+on|\s+for|$)', user_input_lower)
        
        # If no explicit "from", try to extract both cities
        if not from_match and not to_match:
            city_to_city = re.search(r'([a-zA-Z]+)\s+to\s+([a-zA-Z]+)', user_input_lower)
            if city_to_city:
                params['origin'] = city_to_city.group(1).upper()
                params['destination'] = city_to_city.group(2).upper()
        
        if from_match:
            origin_city = from_match.group(1).strip()
            params['origin'] = self._get_city_code(origin_city)
            
        if to_match:
            dest_city = to_match.group(1).strip()
            params['destination'] = self._get_city_code(dest_city)
        
        # Extract date with better patterns
        date_patterns = [
            r'(\d{4}-\d{2}-\d{2})',
            r'(\d{1,2}/\d{1,2}/\d{4})',
            r'(next\s+\w+)',
            r'(tomorrow|today)',
            r'on\s+(\d{4}-\d{2}-\d{2})',
            r'on\s+(\w+\s+\d{1,2})'
        ]
        
        for pattern in date_patterns:
            date_match = re.search(pattern, user_input_lower)
            if date_match:
                raw_date = date_match.group(1)
                params['date'] = self._parse_date(raw_date)
                break
        
        # Extract passenger count
        passenger_match = re.search(r'(\d+)\s+(?:passenger|person|people|adult)', user_input_lower)
        if passenger_match:
            params['passengers'] = int(passenger_match.group(1))
        
        return params

    def _get_city_code(self, city_name: str) -> str:
        """Convert city name to IATA code"""
        city_mapping = {
            'mumbai': 'BOM', 'delhi': 'DEL', 'new delhi': 'DEL',
            'paris': 'CDG', 'london': 'LHR', 'new york': 'JFK', 'nyc': 'JFK',
            'tokyo': 'NRT', 'dubai': 'DXB', 'los angeles': 'LAX', 'la': 'LAX',
            'chicago': 'ORD', 'toronto': 'YYZ', 'sydney': 'SYD',
            'singapore': 'SIN', 'bangalore': 'BLR', 'chennai': 'MAA',
            'kolkata': 'CCU', 'hyderabad': 'HYD', 'pune': 'PNQ',
            'bali': 'DPS', 'bangkok': 'BKK', 'hong kong': 'HKG'
        }
        return city_mapping.get(city_name.lower().strip(), city_name.upper())

    def _parse_date(self, date_str: str) -> str:
        """Parse various date formats to YYYY-MM-DD"""
        try:
            date_str = date_str.lower().strip()
            
            if date_str == 'today':
                return datetime.now().strftime('%Y-%m-%d')
            elif date_str == 'tomorrow':
                return (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
            elif date_str.startswith('next '):
                day_name = date_str.replace('next ', '').strip()
                days_ahead = {
                    'monday': 0, 'tuesday': 1, 'wednesday': 2, 'thursday': 3,
                    'friday': 4, 'saturday': 5, 'sunday': 6
                }.get(day_name, 7)
                
                today = datetime.now()
                next_day = today + timedelta(days=((days_ahead - today.weekday()) % 7))
                return next_day.strftime('%Y-%m-%d')
            elif '/' in date_str:
                return datetime.strptime(date_str, '%m/%d/%Y').strftime('%Y-%m-%d')
            else:
                datetime.strptime(date_str, '%Y-%m-%d')
                return date_str
        except:
            return (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')

    def extract_booking_params(self, user_input: str) -> dict:
        """Extract booking parameters from user input - IMPROVED"""
        params = self.pending_booking.copy()
        
        # Extract flight ID with better patterns
        flight_patterns = [
            r'fl0?(\d+)',                          # FL001, FL1
            r'([a-zA-Z]{2}\d+)',                   # EK501, AI101
            r'flight\s+([a-zA-Z0-9]+)',            # flight EK501
            r'book\s+([a-zA-Z0-9]+)',              # book FL001
        ]
        
        for pattern in flight_patterns:
            flight_match = re.search(pattern, user_input, re.IGNORECASE)
            if flight_match:
                flight_id = flight_match.group(1).upper()
                # Ensure FL format
                if re.match(r'^[A-Z]{2}\d+$', flight_id):
                    flight_id = self._find_flight_id_by_number(flight_id)
                elif not flight_id.startswith('FL'):
                    flight_id = f"FL{flight_id}"
                params['flight_id'] = flight_id
                break
        
        # Extract passenger name - more flexible patterns
        name_patterns = [
            r'for\s+([a-zA-Z\s]+?)(?:\s+-|\s+@|\s+email|$)',
            r'passenger\s+([a-zA-Z\s]+)',
            r'name\s+([a-zA-Z\s]+)',
        ]
        
        for pattern in name_patterns:
            name_match = re.search(pattern, user_input, re.IGNORECASE)
            if name_match:
                params['passenger_name'] = name_match.group(1).strip()
                break
        
        # Extract email
        email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', user_input)
        if email_match:
            params['passenger_email'] = email_match.group(0)
        
        return params

    def _find_flight_id_by_number(self, flight_number: str) -> str:
        """Find flight ID by flight number"""
        flight_mapping = {
            'AI9688': 'FL001', 'AI9886': 'FL002', 'AI2954': 'FL003',
            'AI2928': 'FL004', 'AI2986': 'FL005', 'EK501': 'FL001',
            'EK505': 'FL002', 'EK509': 'FL003', 'EK503': 'FL004',
            'EK2137': 'FL005'
        }
        return flight_mapping.get(flight_number, f"FL{flight_number}")

    def _handle_conversation_flow(self, user_input: str) -> str:
        """Handle step-by-step conversation flow"""
        user_input_lower = user_input.lower()
        
        if self.conversation_state == "waiting_for_origin":
            origin = self._extract_city_from_input(user_input)
            if origin:
                self.conversation_context['origin'] = origin
                self.conversation_state = "waiting_for_destination"
                return f"Great! Flying from {origin}. Where would you like to go?"
            else:
                return "I didn't catch that. Please tell me where you're flying from (e.g., 'from Mumbai')."
        
        elif self.conversation_state == "waiting_for_destination":
            destination = self._extract_city_from_input(user_input)
            if destination:
                self.conversation_context['destination'] = destination
                self.conversation_state = "waiting_for_date"
                return f"Perfect! Flying to {destination}. When would you like to travel? (e.g., 'next Friday', 'tomorrow', or '2024-12-25')"
            else:
                return "Where would you like to fly to? Please specify a destination."
        
        elif self.conversation_state == "waiting_for_date":
            params = self.extract_flight_search_params(user_input)
            if params['date']:
                self.conversation_context['date'] = params['date']
                return self._perform_flight_search()
            else:
                return "When would you like to travel? Please provide a date."
        
        elif self.conversation_state == "waiting_for_booking_details":
            booking_params = self.extract_booking_params(user_input)
            
            # Update pending booking with new info
            if booking_params.get('passenger_name'):
                self.pending_booking['passenger_name'] = booking_params['passenger_name']
            
            if booking_params.get('passenger_email'):
                self.pending_booking['passenger_email'] = booking_params['passenger_email']
            
            # Check if we have all required info
            if not self.pending_booking.get('passenger_name'):
                return "I need the passenger name to complete the booking. Please provide: 'for [Passenger Name]'"
            
            if not self.pending_booking.get('passenger_email'):
                return "I need an email address for the booking confirmation. Please provide: '[email@example.com]'"
            
            # Complete the booking
            self.conversation_state = "idle"
            result = flight_tools.book_flight(
                flight_id=self.pending_booking['flight_id'],
                passenger_name=self.pending_booking['passenger_name'],
                passenger_email=self.pending_booking['passenger_email']
            )
            self.pending_booking = {}  # Clear after booking
            return result
        
        return None

    def _extract_city_from_input(self, user_input: str) -> str:
        """Extract city name from user input"""
        words = user_input.lower().split()
        city_mapping = {
            'mumbai', 'delhi', 'paris', 'london', 'new york', 'tokyo', 'dubai',
            'los angeles', 'chicago', 'toronto', 'sydney', 'singapore', 'bangalore',
            'chennai', 'kolkata', 'hyderabad', 'pune', 'bali', 'bangkok', 'hong kong'
        }
        
        for word in words:
            if word in city_mapping:
                return self._get_city_code(word)
        
        if words:
            return self._get_city_code(words[0])
        
        return None

    def _perform_flight_search(self) -> str:
        """Perform the actual flight search with current context"""
        origin = self.conversation_context.get('origin', 'DEL')
        destination = self.conversation_context.get('destination')
        date = self.conversation_context.get('date')
        
        if not destination or not date:
            return "I'm missing some information. Let's start over."
        
        print(f"🔍 Searching flights: {origin} → {destination} on {date}")
        
        result = flight_tools.search_flights(
            origin=origin,
            destination=destination,
            date=date,
            passengers=self.conversation_context.get('passengers', 1)
        )
        
        self.conversation_state = "idle"
        return result

    def chat(self, user_input: str) -> str:
        """Main chat method with memory and conversation flow"""
        user_input_lower = user_input.lower()
        
        try:
            # Handle ongoing conversation flow first
            flow_response = self._handle_conversation_flow(user_input)
            if flow_response:
                return flow_response

            # Flight search initiation
            if any(word in user_input_lower for word in ['flight', 'fly', 'search', 'find']):
                params = self.extract_flight_search_params(user_input)
                
                # Check what information we have and what we need
                missing_info = []
                
                if not params['destination']:
                    missing_info.append("destination")
                if not params['origin']:
                    missing_info.append("origin") 
                if not params['date']:
                    missing_info.append("date")
                
                if missing_info:
                    # Start conversation flow for missing information
                    if 'origin' in missing_info:
                        self.conversation_state = "waiting_for_origin"
                        return "I can help you book a flight! Where will you be flying from?"
                    elif 'destination' in missing_info:
                        self.conversation_state = "waiting_for_destination"
                        return "Where would you like to fly to?"
                    elif 'date' in missing_info:
                        self.conversation_state = "waiting_for_date"
                        return "When would you like to travel? (e.g., 'next Friday', 'tomorrow')"
                
                # If we have all information, perform search
                self.conversation_context.update(params)
                return self._perform_flight_search()
            
            # Direct flight booking - FIXED LOGIC
            elif any(word in user_input_lower for word in ['book', 'reserve']):
                # Check if this looks like a booking command
                has_flight_id = any(pattern in user_input_lower for pattern in ['fl', 'flight', 'ek', 'ai'])
                has_booking_keywords = any(word in user_input_lower for word in ['for', '@'])
                
                if has_flight_id or has_booking_keywords:
                    booking_params = self.extract_booking_params(user_input)
                    print(f"📋 Extracted booking params: {booking_params}")
                    
                    if booking_params.get('flight_id'):
                        self.pending_booking = booking_params
                        
                        # Check what's missing
                        if not booking_params.get('passenger_name'):
                            self.conversation_state = "waiting_for_booking_details"
                            return f"I can book flight {booking_params['flight_id']} for you! What's the passenger name?"
                        
                        if not booking_params.get('passenger_email'):
                            self.conversation_state = "waiting_for_booking_details"
                            return f"Almost done! I need an email address to send the confirmation for {booking_params['flight_id']}."
                        
                        # Complete booking immediately if all details are present
                        self.conversation_state = "idle"
                        result = flight_tools.book_flight(
                            flight_id=booking_params['flight_id'],
                            passenger_name=booking_params['passenger_name'],
                            passenger_email=booking_params['passenger_email']
                        )
                        self.pending_booking = {}  # Clear pending booking
                        return result
                    else:
                        return "I can book a flight for you! Please specify which flight you want to book (e.g., 'Book FL001')."
                else:
                    return "I can help you book a flight! Please tell me which flight and for whom (e.g., 'Book FL001 for John - john@email.com')."
            
            # Booking status
            elif any(word in user_input_lower for word in ['status', 'booking']):
                booking_match = re.search(r'[Bb][Kk](\d+)', user_input)
                if booking_match:
                    booking_id = f"BK{booking_match.group(1).zfill(6)}"
                    return flight_tools.get_booking_status(booking_id)
                else:
                    return "I can check your booking status! Please provide your booking reference (e.g., 'BK000123')."
            
            # Cancel booking
            elif any(word in user_input_lower for word in ['cancel', 'refund']):
                booking_match = re.search(r'[Bb][Kk](\d+)', user_input)
                if booking_match:
                    booking_id = f"BK{booking_match.group(1).zfill(6)}"
                    return flight_tools.cancel_booking(booking_id)
                else:
                    return "I can help cancel your booking. Please provide your booking reference."
            
            # Destination info
            elif any(word in user_input_lower for word in ['about', 'tell me about', 'info']):
                dest_match = re.search(r'about\s+([a-zA-Z]+)', user_input_lower)
                if dest_match:
                    destination = dest_match.group(1)
                    return self._get_destination_info(destination)
                else:
                    return "I can tell you about destinations! Which place would you like to know about?"
            
            # Help or greeting
            elif any(word in user_input_lower for word in ['hi', 'hello', 'help', 'what can you do']):
                return self._get_help_message()
            
            # Reset conversation
            elif any(word in user_input_lower for word in ['reset', 'start over', 'new search']):
                self.conversation_state = "idle"
                self.conversation_context = {}
                self.pending_booking = {}
                return "✅ Conversation reset! How can I help you with your travel plans?"
            
            # Default response
            else:
                return self._get_help_message()

        except Exception as e:
            print(f"❌ Chat error: {e}")
            return "❌ I encountered an error. Please try again or say 'reset' to start over."

    def _get_destination_info(self, destination: str) -> str:
        """Get information about a destination"""
        destination_info = {
            'bali': """🏝️ **Bali, Indonesia** - Tropical paradise with beaches, temples, and rice terraces. Best time: April-October.""",
            'paris': """🏛️ **Paris, France** - The City of Light, famous for romance and art. Best time: Spring or Fall.""",
            'dubai': """🏙️ **Dubai, UAE** - Ultra-modern city with luxury shopping and futuristic architecture. Best time: Nov-Mar.""",
            'london': """🇬🇧 **London, UK** - Historic city with royal palaces and world-class museums. Best time: May-Sep.""",
            'new york': """🗽 **New York, USA** - The Big Apple with iconic landmarks and Broadway shows. Best time: Spring or Fall.""",
            'tokyo': """🏯 **Tokyo, Japan** - Blend of traditional temples and ultra-modern technology. Best time: Spring or Fall."""
        }
        
        dest_lower = destination.lower()
        return destination_info.get(dest_lower, f"🌍 {destination.title()} is a great travel destination! I recommend checking travel guides for detailed information.")

    def _get_help_message(self) -> str:
        return """
🤖 **Flight Booking Assistant**

I can help you search and book flights step by step! 

**Just say:**
• "I want to book a flight" - I'll guide you through the process
• "Flights to Paris" - I'll ask for missing details
• "Book FL001" - I'll help you complete the booking
• "Status BK000123" - Check your booking
• "Tell me about Bali" - Get destination info
• "Reset" - Start over

**Try these natural conversations:**
You: "I want to fly to Dubai"
Me: "Where will you be flying from?"
You: "From Mumbai" 
Me: "When would you like to travel?"
You: "Next Friday"
Me: "✅ Searching flights from Mumbai to Dubai..."

What would you like to do?
"""

# Create global instance
flight_agent = RealFlightAgent()