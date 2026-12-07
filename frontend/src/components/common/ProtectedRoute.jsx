import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import Loader from './Loader';

const ProtectedRoute = ({ children, requireRescueRole = false, requireAdminRole = false }) => {
  const { user, loading, isAuthenticated } = useAuth();
  const location = useLocation();

  if (loading) {
    return <Loader label="Verifying authorization session..." />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  // Admin-only route protection
  if (requireAdminRole && user?.role !== 'admin') {
    return <Navigate to={user?.role === 'rescue_team' ? '/rescue-dashboard' : '/home'} replace />;
  }

  // Rescue-team or Admin route protection
  if (requireRescueRole && user?.role !== 'rescue_team' && user?.role !== 'admin') {
    return <Navigate to="/home" replace />;
  }

  return children;
};

export default ProtectedRoute;
