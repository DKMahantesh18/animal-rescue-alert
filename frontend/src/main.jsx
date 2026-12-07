import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import { AuthProvider } from './context/AuthContext';
import { RescueGpsProvider } from './context/RescueGpsContext';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <AuthProvider>
      <RescueGpsProvider>
        <App />
      </RescueGpsProvider>
    </AuthProvider>
  </React.StrictMode>
);
