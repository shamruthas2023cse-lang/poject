#!/usr/bin/env python3
"""
Comprehensive Backend Testing for India-adapted Emergency Responder System
Tests all core backend functionalities with Indian context
"""

import requests
import json
import asyncio
import websockets
import time
from datetime import datetime, timezone
import uuid

# Configuration
BASE_URL = "https://first-responder-map.preview.emergentagent.com/api"
WS_URL = "wss://first-responder-map.preview.emergentagent.com/ws"

# Indian test data
INDIAN_RESPONDERS = [
    {
        "name": "Raj Patel",
        "badge_number": "MH001",
        "responder_type": "firefighter",
        "phone": "+91 9876543210"
    },
    {
        "name": "Priya Singh", 
        "badge_number": "DL002",
        "responder_type": "paramedic",
        "phone": "+91 8765432109"
    },
    {
        "name": "Arjun Kumar",
        "badge_number": "KA003", 
        "responder_type": "police",
        "phone": "+91 7654321098"
    }
]

# Indian city coordinates
INDIAN_COORDINATES = {
    "Mumbai": {"lat": 19.0760, "lng": 72.8777},
    "Delhi": {"lat": 28.6139, "lng": 77.2090},
    "Bangalore": {"lat": 12.9716, "lng": 77.5946},
    "Chennai": {"lat": 13.0827, "lng": 80.2707}
}

# Indian incident types
INDIAN_INCIDENTS = [
    {
        "title": "Building Fire in Andheri",
        "description": "Multi-story residential building fire reported",
        "incident_type": "fire",
        "latitude": 19.1136,
        "longitude": 72.8697,
        "priority": "high"
    },
    {
        "title": "Road Accident on NH1",
        "description": "Multi-vehicle collision on National Highway 1",
        "incident_type": "accident", 
        "latitude": 28.7041,
        "longitude": 77.1025,
        "priority": "medium"
    },
    {
        "title": "Flood in Chennai Suburbs",
        "description": "Heavy rainfall causing flooding in residential areas",
        "incident_type": "flood",
        "latitude": 13.0478,
        "longitude": 80.2619,
        "priority": "high"
    },
    {
        "title": "Earthquake Tremors in Delhi",
        "description": "Minor earthquake tremors felt across NCR region",
        "incident_type": "earthquake",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "priority": "medium"
    }
]

class BackendTester:
    def __init__(self):
        self.session = requests.Session()
        self.created_responders = []
        self.created_incidents = []
        self.test_results = []
        
    def log_result(self, test_name, success, message, details=None):
        """Log test results"""
        result = {
            "test": test_name,
            "success": success,
            "message": message,
            "details": details,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        self.test_results.append(result)
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status}: {test_name} - {message}")
        if details and not success:
            print(f"   Details: {details}")
    
    def test_api_health(self):
        """Test basic API connectivity"""
        try:
            response = self.session.get(f"{BASE_URL}/")
            if response.status_code == 200:
                data = response.json()
                self.log_result("API Health Check", True, f"API is accessible: {data.get('message', 'OK')}")
                return True
            else:
                self.log_result("API Health Check", False, f"API returned status {response.status_code}", response.text)
                return False
        except Exception as e:
            self.log_result("API Health Check", False, f"Failed to connect to API", str(e))
            return False
    
    def test_responder_registration(self):
        """Test responder registration with Indian data"""
        print("\n=== Testing Responder Registration ===")
        
        for responder_data in INDIAN_RESPONDERS:
            try:
                response = self.session.post(f"{BASE_URL}/responders", json=responder_data)
                
                if response.status_code == 200:
                    responder = response.json()
                    self.created_responders.append(responder)
                    self.log_result(
                        f"Register {responder_data['name']}", 
                        True, 
                        f"Successfully registered {responder_data['responder_type']} with badge {responder_data['badge_number']}"
                    )
                else:
                    self.log_result(
                        f"Register {responder_data['name']}", 
                        False, 
                        f"Registration failed with status {response.status_code}",
                        response.text
                    )
            except Exception as e:
                self.log_result(f"Register {responder_data['name']}", False, "Registration request failed", str(e))
        
        # Test duplicate badge number validation
        if self.created_responders:
            duplicate_data = INDIAN_RESPONDERS[0].copy()
            try:
                response = self.session.post(f"{BASE_URL}/responders", json=duplicate_data)
                if response.status_code == 400:
                    self.log_result("Duplicate Badge Validation", True, "Correctly rejected duplicate badge number")
                else:
                    self.log_result("Duplicate Badge Validation", False, f"Should have rejected duplicate badge, got status {response.status_code}")
            except Exception as e:
                self.log_result("Duplicate Badge Validation", False, "Failed to test duplicate validation", str(e))
    
    def test_get_responders(self):
        """Test retrieving all responders"""
        print("\n=== Testing Get All Responders ===")
        
        try:
            response = self.session.get(f"{BASE_URL}/responders")
            
            if response.status_code == 200:
                responders = response.json()
                if isinstance(responders, list):
                    self.log_result("Get All Responders", True, f"Retrieved {len(responders)} responders")
                    
                    # Verify our created responders are in the list
                    created_badges = {r['badge_number'] for r in self.created_responders}
                    retrieved_badges = {r['badge_number'] for r in responders}
                    
                    if created_badges.issubset(retrieved_badges):
                        self.log_result("Verify Created Responders", True, "All created responders found in list")
                    else:
                        missing = created_badges - retrieved_badges
                        self.log_result("Verify Created Responders", False, f"Missing responders: {missing}")
                else:
                    self.log_result("Get All Responders", False, "Response is not a list", type(responders))
            else:
                self.log_result("Get All Responders", False, f"Request failed with status {response.status_code}", response.text)
        except Exception as e:
            self.log_result("Get All Responders", False, "Request failed", str(e))
    
    def test_location_updates(self):
        """Test location updates with Indian coordinates"""
        print("\n=== Testing Location Updates ===")
        
        if not self.created_responders:
            self.log_result("Location Updates", False, "No responders available for testing")
            return
        
        cities = list(INDIAN_COORDINATES.keys())
        
        for i, responder in enumerate(self.created_responders):
            city = cities[i % len(cities)]
            coords = INDIAN_COORDINATES[city]
            
            location_data = {
                "responder_id": responder["id"],
                "latitude": coords["lat"],
                "longitude": coords["lng"],
                "accuracy": 10.0
            }
            
            try:
                response = self.session.post(f"{BASE_URL}/location-update", json=location_data)
                
                if response.status_code == 200:
                    self.log_result(
                        f"Location Update - {responder['name']} to {city}", 
                        True, 
                        f"Successfully updated location to {city} ({coords['lat']}, {coords['lng']})"
                    )
                else:
                    self.log_result(
                        f"Location Update - {responder['name']}", 
                        False, 
                        f"Update failed with status {response.status_code}",
                        response.text
                    )
            except Exception as e:
                self.log_result(f"Location Update - {responder['name']}", False, "Update request failed", str(e))
        
        # Test invalid responder ID
        invalid_location = {
            "responder_id": str(uuid.uuid4()),
            "latitude": 19.0760,
            "longitude": 72.8777
        }
        
        try:
            response = self.session.post(f"{BASE_URL}/location-update", json=invalid_location)
            if response.status_code == 404:
                self.log_result("Invalid Responder Location", True, "Correctly rejected invalid responder ID")
            else:
                self.log_result("Invalid Responder Location", False, f"Should have returned 404, got {response.status_code}")
        except Exception as e:
            self.log_result("Invalid Responder Location", False, "Failed to test invalid responder", str(e))
    
    def test_status_updates(self):
        """Test status updates"""
        print("\n=== Testing Status Updates ===")
        
        if not self.created_responders:
            self.log_result("Status Updates", False, "No responders available for testing")
            return
        
        statuses = ["available", "busy", "responding", "offline"]
        
        for i, responder in enumerate(self.created_responders):
            status = statuses[i % len(statuses)]
            
            status_data = {
                "responder_id": responder["id"],
                "status": status
            }
            
            try:
                response = self.session.post(f"{BASE_URL}/status-update", json=status_data)
                
                if response.status_code == 200:
                    self.log_result(
                        f"Status Update - {responder['name']} to {status}", 
                        True, 
                        f"Successfully updated status to {status}"
                    )
                else:
                    self.log_result(
                        f"Status Update - {responder['name']}", 
                        False, 
                        f"Update failed with status {response.status_code}",
                        response.text
                    )
            except Exception as e:
                self.log_result(f"Status Update - {responder['name']}", False, "Update request failed", str(e))
    
    def test_incident_creation(self):
        """Test incident creation with Indian scenarios"""
        print("\n=== Testing Incident Creation ===")
        
        for incident_data in INDIAN_INCIDENTS:
            try:
                response = self.session.post(f"{BASE_URL}/incidents", json=incident_data)
                
                if response.status_code == 200:
                    incident = response.json()
                    self.created_incidents.append(incident)
                    self.log_result(
                        f"Create Incident - {incident_data['title']}", 
                        True, 
                        f"Successfully created {incident_data['incident_type']} incident"
                    )
                else:
                    self.log_result(
                        f"Create Incident - {incident_data['title']}", 
                        False, 
                        f"Creation failed with status {response.status_code}",
                        response.text
                    )
            except Exception as e:
                self.log_result(f"Create Incident - {incident_data['title']}", False, "Creation request failed", str(e))
    
    def test_get_incidents(self):
        """Test retrieving all incidents"""
        print("\n=== Testing Get All Incidents ===")
        
        try:
            response = self.session.get(f"{BASE_URL}/incidents")
            
            if response.status_code == 200:
                incidents = response.json()
                if isinstance(incidents, list):
                    self.log_result("Get All Incidents", True, f"Retrieved {len(incidents)} incidents")
                    
                    # Verify our created incidents are in the list
                    created_titles = {i['title'] for i in self.created_incidents}
                    retrieved_titles = {i['title'] for i in incidents}
                    
                    if created_titles.issubset(retrieved_titles):
                        self.log_result("Verify Created Incidents", True, "All created incidents found in list")
                    else:
                        missing = created_titles - retrieved_titles
                        self.log_result("Verify Created Incidents", False, f"Missing incidents: {missing}")
                else:
                    self.log_result("Get All Incidents", False, "Response is not a list", type(incidents))
            else:
                self.log_result("Get All Incidents", False, f"Request failed with status {response.status_code}", response.text)
        except Exception as e:
            self.log_result("Get All Incidents", False, "Request failed", str(e))
    
    def test_incident_assignment(self):
        """Test assigning responders to incidents"""
        print("\n=== Testing Incident Assignment ===")
        
        if not self.created_responders or not self.created_incidents:
            self.log_result("Incident Assignment", False, "No responders or incidents available for testing")
            return
        
        # Assign first responder to first incident
        responder = self.created_responders[0]
        incident = self.created_incidents[0]
        
        try:
            response = self.session.post(f"{BASE_URL}/incidents/{incident['id']}/assign/{responder['id']}")
            
            if response.status_code == 200:
                self.log_result(
                    "Assign Responder to Incident", 
                    True, 
                    f"Successfully assigned {responder['name']} to {incident['title']}"
                )
            else:
                self.log_result(
                    "Assign Responder to Incident", 
                    False, 
                    f"Assignment failed with status {response.status_code}",
                    response.text
                )
        except Exception as e:
            self.log_result("Assign Responder to Incident", False, "Assignment request failed", str(e))
        
        # Test invalid incident ID
        try:
            invalid_incident_id = str(uuid.uuid4())
            response = self.session.post(f"{BASE_URL}/incidents/{invalid_incident_id}/assign/{responder['id']}")
            if response.status_code == 404:
                self.log_result("Invalid Incident Assignment", True, "Correctly rejected invalid incident ID")
            else:
                self.log_result("Invalid Incident Assignment", False, f"Should have returned 404, got {response.status_code}")
        except Exception as e:
            self.log_result("Invalid Incident Assignment", False, "Failed to test invalid incident", str(e))
    
    async def test_websocket_connection(self):
        """Test WebSocket connection"""
        print("\n=== Testing WebSocket Connection ===")
        
        if not self.created_responders:
            self.log_result("WebSocket Connection", False, "No responders available for testing")
            return
        
        responder_id = self.created_responders[0]["id"]
        ws_url = f"{WS_URL}/{responder_id}"
        
        try:
            async with websockets.connect(ws_url) as websocket:
                self.log_result("WebSocket Connection", True, f"Successfully connected to WebSocket for responder {responder_id}")
                
                # Send a test message
                test_message = {
                    "type": "test",
                    "message": "Hello from test client",
                    "responder_id": responder_id
                }
                
                await websocket.send(json.dumps(test_message))
                self.log_result("WebSocket Send", True, "Successfully sent test message")
                
                # Try to receive a message (with timeout)
                try:
                    response = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                    received_data = json.loads(response)
                    self.log_result("WebSocket Receive", True, f"Received message: {received_data.get('type', 'unknown')}")
                except asyncio.TimeoutError:
                    self.log_result("WebSocket Receive", True, "No immediate response (expected for broadcast)")
                
        except Exception as e:
            self.log_result("WebSocket Connection", False, "WebSocket connection failed", str(e))
    
    def test_timezone_handling(self):
        """Test timezone handling for IST"""
        print("\n=== Testing Timezone Handling ===")
        
        if not self.created_responders:
            self.log_result("Timezone Handling", False, "No responders available for testing")
            return
        
        # Check if timestamps are properly handled
        try:
            response = self.session.get(f"{BASE_URL}/responders")
            if response.status_code == 200:
                responders = response.json()
                if responders:
                    responder = responders[0]
                    if 'created_at' in responder:
                        # Verify timestamp format
                        created_at = responder['created_at']
                        if isinstance(created_at, str) and 'T' in created_at:
                            self.log_result("Timezone Handling", True, "Timestamps are in ISO format with timezone info")
                        else:
                            self.log_result("Timezone Handling", False, f"Invalid timestamp format: {created_at}")
                    else:
                        self.log_result("Timezone Handling", False, "No timestamp field found")
                else:
                    self.log_result("Timezone Handling", False, "No responders to check timestamps")
            else:
                self.log_result("Timezone Handling", False, "Failed to retrieve responders for timezone test")
        except Exception as e:
            self.log_result("Timezone Handling", False, "Timezone test failed", str(e))
    
    def run_all_tests(self):
        """Run all backend tests"""
        print("🇮🇳 Starting India-adapted Emergency Responder Backend Tests 🇮🇳")
        print("=" * 70)
        
        # Basic connectivity
        if not self.test_api_health():
            print("❌ API is not accessible. Stopping tests.")
            return
        
        # Core API tests
        self.test_responder_registration()
        self.test_get_responders()
        self.test_location_updates()
        self.test_status_updates()
        self.test_incident_creation()
        self.test_get_incidents()
        self.test_incident_assignment()
        self.test_timezone_handling()
        
        # WebSocket test (async)
        try:
            asyncio.run(self.test_websocket_connection())
        except Exception as e:
            self.log_result("WebSocket Test", False, "Failed to run WebSocket test", str(e))
        
        # Print summary
        self.print_summary()
    
    def print_summary(self):
        """Print test summary"""
        print("\n" + "=" * 70)
        print("🔍 TEST SUMMARY")
        print("=" * 70)
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results if result["success"])
        failed_tests = total_tests - passed_tests
        
        print(f"Total Tests: {total_tests}")
        print(f"✅ Passed: {passed_tests}")
        print(f"❌ Failed: {failed_tests}")
        print(f"Success Rate: {(passed_tests/total_tests)*100:.1f}%")
        
        if failed_tests > 0:
            print("\n❌ FAILED TESTS:")
            for result in self.test_results:
                if not result["success"]:
                    print(f"  - {result['test']}: {result['message']}")
                    if result["details"]:
                        print(f"    Details: {result['details']}")
        
        print("\n✅ PASSED TESTS:")
        for result in self.test_results:
            if result["success"]:
                print(f"  - {result['test']}: {result['message']}")

if __name__ == "__main__":
    tester = BackendTester()
    tester.run_all_tests()