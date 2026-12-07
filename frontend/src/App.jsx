import React from 'react';
import { BrowserRouter as Router, Navigate, Routes, Route, useLocation } from 'react-router-dom';
import Navbar from './components/common/Navbar';
import ProtectedRoute from './components/common/ProtectedRoute';
import ErrorBoundary from './components/common/ErrorBoundary';
import CitizenTrackingHandoff from './components/reports/CitizenTrackingHandoff';

import Home from './pages/Home';
import Login from './pages/Login';
import Register from './pages/Register';
import ReportAnimal from './pages/ReportAnimal';
import MyReports from './pages/MyReports';
import ReportDetails from './pages/ReportDetails';
import RescueDashboard from './pages/RescueDashboard';
import MapView from './pages/MapView';
import Profile from './pages/Profile';
import Admin from './pages/Admin';
import RescueTracking from './pages/RescueTracking';
import RescueNavigation from './pages/RescueNavigation';

function AppNavigation() {
  const { pathname } = useLocation();
  return /^\/(tracking|rescue-navigation)\/[^/]+\/?$/.test(pathname) ? null : <Navbar />;
}

function App() {
  return (
    <Router>
      <CitizenTrackingHandoff />
      <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
        <AppNavigation />
        <main style={{ flex: 1 }}>
          <ErrorBoundary>
            <Routes>
            <Route path="/" element={<Navigate to="/login" replace />} />
            <Route path="/home" element={<Home />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/map" element={<MapView />} />

            <Route
              path="/report"
              element={
                <ProtectedRoute>
                  <ReportAnimal />
                </ProtectedRoute>
              }
            />

            <Route
              path="/my-reports"
              element={
                <ProtectedRoute>
                  <MyReports />
                </ProtectedRoute>
              }
            />

            <Route path="/reports/:id" element={<ReportDetails />} />
            <Route
              path="/tracking/:id"
              element={
                <ProtectedRoute>
                  <RescueTracking />
                </ProtectedRoute>
              }
            />
            <Route
              path="/rescue-navigation/:id"
              element={
                <ProtectedRoute requireRescueRole>
                  <RescueNavigation />
                </ProtectedRoute>
              }
            />

            <Route
              path="/rescue-dashboard"
              element={
                <ProtectedRoute requireRescueRole={true}>
                  <RescueDashboard initialTab="pending" />
                </ProtectedRoute>
              }
            />

            <Route
              path="/my-rescue-requests"
              element={
                <ProtectedRoute requireRescueRole={true}>
                  <RescueDashboard initialTab="my_requests" />
                </ProtectedRoute>
              }
            />

            <Route
              path="/admin"
              element={
                <ProtectedRoute requireAdminRole={true}>
                  <Admin />
                </ProtectedRoute>
              }
            />

            <Route
              path="/profile"
              element={
                <ProtectedRoute>
                  <Profile />
                </ProtectedRoute>
              }
            />
            </Routes>
          </ErrorBoundary>
        </main>
      </div>
    </Router>
  );
}

export default App;
