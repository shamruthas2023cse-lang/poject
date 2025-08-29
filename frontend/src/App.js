import React, { useState, useEffect, useCallback } from 'react';
import './App.css';
import axios from 'axios';
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;
const WS_URL = BACKEND_URL.replace('https://', 'wss://').replace('http://', 'ws://');

// Fix for default markers in react-leaflet
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: require('leaflet/dist/images/marker-icon-2x.png'),
  iconUrl: require('leaflet/dist/images/marker-icon.png'),
  shadowUrl: require('leaflet/dist/images/marker-shadow.png'),
});

// Custom icons for different responder types
const responderIcons = {
  firefighter: new L.Icon({
    iconUrl: 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSIjZGMyNjI2IiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS13aWR0aD0iMiI+PGNpcmNsZSBjeD0iMTIiIGN5PSIxMiIgcj0iOCIvPjx0ZXh0IHg9IjEyIiB5PSIxNiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZmlsbD0iI2ZmZiIgZm9udC1zaXplPSIxMCIgZm9udC1mYW1pbHk9IkFyaWFsIj5GPC90ZXh0Pjwvc3ZnPg==',
    iconSize: [25, 25],
    iconAnchor: [12, 12],
  }),
  paramedic: new L.Icon({
    iconUrl: 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSIjMTY5OTY5IiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS13aWR0aD0iMiI+PGNpcmNsZSBjeD0iMTIiIGN5PSIxMiIgcj0iOCIvPjx0ZXh0IHg9IjEyIiB5PSIxNiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZmlsbD0iI2ZmZiIgZm9udC1zaXplPSIxMCIgZm9udC1mYW1pbHk9IkFyaWFsIj5QPC90ZXh0Pjwvc3ZnPg==',
    iconSize: [25, 25],
    iconAnchor: [12, 12],
  }),
  police: new L.Icon({
    iconUrl: 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSIjMjU2M2ViIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS13aWR0aD0iMiI+PGNpcmNsZSBjeD0iMTIiIGN5PSIxMiIgcj0iOCIvPjx0ZXh0IHg9IjEyIiB5PSIxNiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZmlsbD0iI2ZmZiIgZm9udC1zaXplPSIxMCIgZm9udC1mYW1pbHk9IkFyaWFsIj5QPC90ZXh0Pjwvc3ZnPg==',
    iconSize: [25, 25],
    iconAnchor: [12, 12],
  }),
};

const incidentIcon = new L.Icon({
  iconUrl: 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSIjZWY0NDQ0IiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS13aWR0aD0iMiI+PGNpcmNsZSBjeD0iMTIiIGN5PSIxMiIgcj0iOCIvPjx0ZXh0IHg9IjEyIiB5PSIxNiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZmlsbD0iI2ZmZiIgZm9udC1zaXplPSIxMiIgZm9udC1mYW1pbHk9IkFyaWFsIj4hPC90ZXh0Pjwvc3ZnPg==',
  iconSize: [30, 30],
  iconAnchor: [15, 15],
});

function App() {
  const [responders, setResponders] = useState([]);
  const [incidents, setIncidents] = useState([]);
  const [currentResponder, setCurrentResponder] = useState(null);
  const [isRegistering, setIsRegistering] = useState(false);
  const [ws, setWs] = useState(null);
  const [watchId, setWatchId] = useState(null);
  const [view, setView] = useState('dashboard'); // dashboard, register, create-incident

  // Registration form state
  const [registrationForm, setRegistrationForm] = useState({
    name: '',
    badge_number: '',
    responder_type: 'firefighter',
    phone: ''
  });

  // Incident form state
  const [incidentForm, setIncidentForm] = useState({
    title: '',
    description: '',
    incident_type: 'medical',
    priority: 'medium',
    latitude: 19.0760, // Mumbai coordinates
    longitude: 72.8777
  });

  // Load responders and incidents
  useEffect(() => {
    loadResponders();
    loadIncidents();
  }, []);

  // Setup WebSocket connection
  useEffect(() => {
    if (currentResponder) {
      const websocket = new WebSocket(`${WS_URL}/ws/${currentResponder.id}`);
      
      websocket.onopen = () => {
        console.log('WebSocket connected');
        setWs(websocket);
      };

      websocket.onmessage = (event) => {
        const message = JSON.parse(event.data);
        handleWebSocketMessage(message);
      };

      websocket.onclose = () => {
        console.log('WebSocket disconnected');
        setWs(null);
      };

      return () => {
        websocket.close();
      };
    }
  }, [currentResponder]);

  // Setup geolocation tracking
  useEffect(() => {
    if (currentResponder && navigator.geolocation) {
      const id = navigator.geolocation.watchPosition(
        (position) => {
          const { latitude, longitude, accuracy } = position.coords;
          updateLocation(latitude, longitude, accuracy);
        },
        (error) => {
          console.error('Geolocation error:', error);
        },
        {
          enableHighAccuracy: true,
          timeout: 5000,
          maximumAge: 0
        }
      );
      setWatchId(id);

      return () => {
        if (id) {
          navigator.geolocation.clearWatch(id);
        }
      };
    }
  }, [currentResponder]);

  const loadResponders = async () => {
    try {
      const response = await axios.get(`${API}/responders`);
      setResponders(response.data);
    } catch (error) {
      console.error('Error loading responders:', error);
    }
  };

  const loadIncidents = async () => {
    try {
      const response = await axios.get(`${API}/incidents`);
      setIncidents(response.data);
    } catch (error) {
      console.error('Error loading incidents:', error);
    }
  };

  const handleWebSocketMessage = (message) => {
    switch (message.type) {
      case 'location_update':
        setResponders(prev => prev.map(r => 
          r.id === message.responder.id ? message.responder : r
        ));
        break;
      case 'status_update':
        setResponders(prev => prev.map(r => 
          r.id === message.responder.id ? message.responder : r
        ));
        break;
      case 'new_incident':
        setIncidents(prev => [...prev, message.incident]);
        break;
      case 'incident_assignment':
        setIncidents(prev => prev.map(i => 
          i.id === message.incident.id ? message.incident : i
        ));
        break;
      default:
        break;
    }
  };

  const updateLocation = async (latitude, longitude, accuracy) => {
    if (!currentResponder) return;

    try {
      await axios.post(`${API}/location-update`, {
        responder_id: currentResponder.id,
        latitude,
        longitude,
        accuracy
      });
    } catch (error) {
      console.error('Error updating location:', error);
    }
  };

  const updateStatus = async (status) => {
    if (!currentResponder) return;

    try {
      await axios.post(`${API}/status-update`, {
        responder_id: currentResponder.id,
        status
      });
    } catch (error) {
      console.error('Error updating status:', error);
    }
  };

  const registerResponder = async (e) => {
    e.preventDefault();
    setIsRegistering(true);

    try {
      const response = await axios.post(`${API}/responders`, registrationForm);
      setCurrentResponder(response.data);
      setView('dashboard');
      setRegistrationForm({ name: '', badge_number: '', responder_type: 'firefighter', phone: '' });
      await loadResponders();
    } catch (error) {
      console.error('Error registering responder:', error);
      alert('Error registering responder: ' + (error.response?.data?.detail || error.message));
    } finally {
      setIsRegistering(false);
    }
  };

  const createIncident = async (e) => {
    e.preventDefault();

    try {
      await axios.post(`${API}/incidents`, incidentForm);
      setView('dashboard');
      setIncidentForm({
        title: '',
        description: '',
        incident_type: 'medical',
        priority: 'medium',
        latitude: 19.0760, // Mumbai coordinates
        longitude: 72.8777
      });
      await loadIncidents();
    } catch (error) {
      console.error('Error creating incident:', error);
      alert('Error creating incident: ' + error.message);
    }
  };

  const assignResponderToIncident = async (incidentId, responderId) => {
    try {
      await axios.post(`${API}/incidents/${incidentId}/assign/${responderId}`);
      await loadIncidents();
      await loadResponders();
    } catch (error) {
      console.error('Error assigning responder:', error);
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'available': return 'bg-green-500';
      case 'busy': return 'bg-yellow-500';
      case 'responding': return 'bg-red-500';
      case 'offline': return 'bg-gray-500';
      default: return 'bg-gray-500';
    }
  };

  const getTypeColor = (type) => {
    switch (type) {
      case 'firefighter': return 'text-red-600';
      case 'paramedic': return 'text-green-600';
      case 'police': return 'text-blue-600';
      default: return 'text-gray-600';
    }
  };

  if (view === 'register') {
    return (
      <div className="min-h-screen bg-gray-100 flex items-center justify-center p-4">
        <div className="bg-white rounded-lg shadow-md p-6 w-full max-w-md">
          <h2 className="text-2xl font-bold text-center text-gray-800 mb-6">Register as Emergency Responder</h2>
          
          <form onSubmit={registerResponder}>
            <div className="mb-4">
              <label className="block text-gray-700 text-sm font-bold mb-2">Name</label>
              <input
                type="text"
                value={registrationForm.name}
                onChange={(e) => setRegistrationForm({...registrationForm, name: e.target.value})}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
              />
            </div>

            <div className="mb-4">
              <label className="block text-gray-700 text-sm font-bold mb-2">Badge Number</label>
              <input
                type="text"
                value={registrationForm.badge_number}
                onChange={(e) => setRegistrationForm({...registrationForm, badge_number: e.target.value})}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
              />
            </div>

            <div className="mb-4">
              <label className="block text-gray-700 text-sm font-bold mb-2">Responder Type</label>
              <select
                value={registrationForm.responder_type}
                onChange={(e) => setRegistrationForm({...registrationForm, responder_type: e.target.value})}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="firefighter">Firefighter</option>
                <option value="paramedic">Paramedic</option>
                <option value="police">Police Officer</option>
              </select>
            </div>

            <div className="mb-6">
              <label className="block text-gray-700 text-sm font-bold mb-2">Phone Number (Optional)</label>
              <input
                type="tel"
                value={registrationForm.phone}
                onChange={(e) => setRegistrationForm({...registrationForm, phone: e.target.value})}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <button
              type="submit"
              disabled={isRegistering}
              className="w-full bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50"
            >
              {isRegistering ? 'Registering...' : 'Register'}
            </button>
          </form>

          <button
            onClick={() => setView('dashboard')}
            className="w-full mt-4 bg-gray-600 text-white py-2 px-4 rounded-md hover:bg-gray-700"
          >
            Back to Dashboard
          </button>
        </div>
      </div>
    );
  }

  if (view === 'create-incident') {
    return (
      <div className="min-h-screen bg-gray-100 flex items-center justify-center p-4">
        <div className="bg-white rounded-lg shadow-md p-6 w-full max-w-md">
          <h2 className="text-2xl font-bold text-center text-gray-800 mb-6">Create New Incident</h2>
          
          <form onSubmit={createIncident}>
            <div className="mb-4">
              <label className="block text-gray-700 text-sm font-bold mb-2">Title</label>
              <input
                type="text"
                value={incidentForm.title}
                onChange={(e) => setIncidentForm({...incidentForm, title: e.target.value})}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
              />
            </div>

            <div className="mb-4">
              <label className="block text-gray-700 text-sm font-bold mb-2">Description</label>
              <textarea
                value={incidentForm.description}
                onChange={(e) => setIncidentForm({...incidentForm, description: e.target.value})}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                rows="3"
                required
              />
            </div>

            <div className="mb-4">
              <label className="block text-gray-700 text-sm font-bold mb-2">Incident Type</label>
              <select
                value={incidentForm.incident_type}
                onChange={(e) => setIncidentForm({...incidentForm, incident_type: e.target.value})}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="medical">Medical Emergency</option>
                <option value="fire">Fire</option>
                <option value="crime">Crime</option>
                <option value="accident">Traffic Accident</option>
                <option value="flood">Flood</option>
                <option value="earthquake">Earthquake</option>
                <option value="other">Other</option>
              </select>
            </div>

            <div className="mb-4">
              <label className="block text-gray-700 text-sm font-bold mb-2">Priority</label>
              <select
                value={incidentForm.priority}
                onChange={(e) => setIncidentForm({...incidentForm, priority: e.target.value})}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-4 mb-6">
              <div>
                <label className="block text-gray-700 text-sm font-bold mb-2">Latitude</label>
                <input
                  type="number"
                  step="any"
                  value={incidentForm.latitude}
                  onChange={(e) => setIncidentForm({...incidentForm, latitude: parseFloat(e.target.value)})}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-gray-700 text-sm font-bold mb-2">Longitude</label>
                <input
                  type="number"
                  step="any"
                  value={incidentForm.longitude}
                  onChange={(e) => setIncidentForm({...incidentForm, longitude: parseFloat(e.target.value)})}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              className="w-full bg-red-600 text-white py-2 px-4 rounded-md hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-red-500"
            >
              Create Incident
            </button>
          </form>

          <button
            onClick={() => setView('dashboard')}
            className="w-full mt-4 bg-gray-600 text-white py-2 px-4 rounded-md hover:bg-gray-700"
          >
            Back to Dashboard
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-100">
      {/* Header */}
      <div className="bg-white shadow-md p-4">
        <div className="max-w-7xl mx-auto flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-800">Indian Emergency Response Dashboard</h1>
          
          <div className="flex gap-4">
            <button
              onClick={() => setView('register')}
              className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700"
            >
              Register Responder
            </button>
            <button
              onClick={() => setView('create-incident')}
              className="bg-red-600 text-white px-4 py-2 rounded-md hover:bg-red-700"
            >
              Create Incident
            </button>
          </div>
        </div>

        {currentResponder && (
          <div className="max-w-7xl mx-auto mt-4 p-4 bg-blue-50 rounded-lg">
            <div className="flex justify-between items-center">
              <div>
                <span className="font-semibold">Logged in as: </span>
                <span className={`font-bold ${getTypeColor(currentResponder.responder_type)}`}>
                  {currentResponder.name} ({currentResponder.badge_number})
                </span>
                <span className={`ml-2 px-2 py-1 rounded text-xs text-white ${getStatusColor(currentResponder.status)}`}>
                  {currentResponder.status}
                </span>
              </div>
              
              <div className="flex gap-2">
                <button
                  onClick={() => updateStatus('available')}
                  className="bg-green-600 text-white px-3 py-1 rounded text-sm hover:bg-green-700"
                >
                  Available
                </button>
                <button
                  onClick={() => updateStatus('busy')}
                  className="bg-yellow-600 text-white px-3 py-1 rounded text-sm hover:bg-yellow-700"
                >
                  Busy
                </button>
                <button
                  onClick={() => updateStatus('offline')}
                  className="bg-gray-600 text-white px-3 py-1 rounded text-sm hover:bg-gray-700"
                >
                  Offline
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto p-4">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Map */}
          <div className="lg:col-span-2">
            <div className="bg-white rounded-lg shadow-md h-96 lg:h-[600px]">
              <MapContainer 
                center={[20.5937, 78.9629]} // Center of India
                zoom={5} 
                style={{ height: '100%', width: '100%' }}
                className="rounded-lg"
              >
                <TileLayer
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
                
                {/* Responder Markers */}
                {responders.map((responder) => 
                  responder.current_latitude && responder.current_longitude ? (
                    <Marker
                      key={responder.id}
                      position={[responder.current_latitude, responder.current_longitude]}
                      icon={responderIcons[responder.responder_type]}
                    >
                      <Popup>
                        <div>
                          <strong>{responder.name}</strong><br/>
                          Badge: {responder.badge_number}<br/>
                          Type: {responder.responder_type}<br/>
                          Status: <span className={`font-semibold ${getStatusColor(responder.status).replace('bg-', 'text-')}`}>
                            {responder.status}
                          </span><br/>
                          {responder.phone && `Phone: ${responder.phone}`}
                        </div>
                      </Popup>
                    </Marker>
                  ) : null
                )}

                {/* Incident Markers */}
                {incidents.map((incident) => (
                  <Marker
                    key={incident.id}
                    position={[incident.latitude, incident.longitude]}
                    icon={incidentIcon}
                  >
                    <Popup>
                      <div>
                        <strong>{incident.title}</strong><br/>
                        Type: {incident.incident_type}<br/>
                        Priority: <span className={`font-semibold ${
                          incident.priority === 'critical' ? 'text-red-600' :
                          incident.priority === 'high' ? 'text-orange-600' :
                          incident.priority === 'medium' ? 'text-yellow-600' : 'text-green-600'
                        }`}>{incident.priority}</span><br/>
                        Description: {incident.description}<br/>
                        Assigned: {incident.assigned_responders.length} responders
                      </div>
                    </Popup>
                  </Marker>
                ))}
              </MapContainer>
            </div>
          </div>

          {/* Sidebar */}
          <div className="space-y-6">
            {/* Active Responders */}
            <div className="bg-white rounded-lg shadow-md p-4">
              <h3 className="text-lg font-semibold text-gray-800 mb-4">Active Responders ({responders.length})</h3>
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {responders.map((responder) => (
                  <div key={responder.id} className="flex justify-between items-center p-2 bg-gray-50 rounded">
                    <div>
                      <div className="font-medium text-sm">{responder.name}</div>
                      <div className={`text-xs ${getTypeColor(responder.responder_type)}`}>
                        {responder.responder_type} - {responder.badge_number}
                      </div>
                    </div>
                    <span className={`px-2 py-1 rounded text-xs text-white ${getStatusColor(responder.status)}`}>
                      {responder.status}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Active Incidents */}
            <div className="bg-white rounded-lg shadow-md p-4">
              <h3 className="text-lg font-semibold text-gray-800 mb-4">Active Incidents ({incidents.length})</h3>
              <div className="space-y-3 max-h-64 overflow-y-auto">
                {incidents.map((incident) => (
                  <div key={incident.id} className="p-3 border border-gray-200 rounded">
                    <div className="flex justify-between items-start mb-2">
                      <h4 className="font-medium text-sm">{incident.title}</h4>
                      <span className={`px-2 py-1 rounded text-xs font-medium ${
                        incident.priority === 'critical' ? 'bg-red-100 text-red-800' :
                        incident.priority === 'high' ? 'bg-orange-100 text-orange-800' :
                        incident.priority === 'medium' ? 'bg-yellow-100 text-yellow-800' : 'bg-green-100 text-green-800'
                      }`}>
                        {incident.priority}
                      </span>
                    </div>
                    <div className="text-xs text-gray-600 mb-2">{incident.incident_type}</div>
                    <div className="text-xs text-gray-500 mb-2">{incident.description}</div>
                    <div className="text-xs text-gray-500">
                      Assigned: {incident.assigned_responders.length} responders
                    </div>
                    
                    {currentResponder && !incident.assigned_responders.includes(currentResponder.id) && (
                      <button
                        onClick={() => assignResponderToIncident(incident.id, currentResponder.id)}
                        className="mt-2 text-xs bg-blue-600 text-white px-2 py-1 rounded hover:bg-blue-700"
                      >
                        Respond to Incident
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;