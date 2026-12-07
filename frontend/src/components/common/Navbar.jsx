import React, { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { PawPrint, MapPin, PlusCircle, ShieldAlert, ShieldCheck, User, LogOut, FileText, HeartHandshake, Menu, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import NotificationBell from './NotificationBell';

const Navbar = () => {
  const { user, isAuthenticated, logout, isAdmin } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButton = useRef(null);

  useEffect(() => setMenuOpen(false), [pathname]);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const isRescueOnly = user?.role === 'rescue_team';

  const handleMenuKey = (event) => {
    if (event.key === 'Escape' && menuOpen) {
      setMenuOpen(false);
      menuButton.current?.focus();
    }
  };

  return (
    <header className={isAuthenticated ? 'navbar navbar--account' : 'navbar navbar--guest'} onKeyDown={handleMenuKey}>
      <div className="navbar-container">
        <Link to={isRescueOnly ? '/rescue-dashboard' : isAuthenticated ? '/home' : '/login'} className="brand-logo">
          <span className="brand-logo__mark"><PawPrint size={21} aria-hidden="true" /></span>
          <span>RescueAlert</span>
        </Link>

        {isAuthenticated && (
          <button
            className="navbar-menu-toggle"
            type="button"
            ref={menuButton}
            aria-controls="main-navigation"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen(!menuOpen)}
          >
            {menuOpen ? <X size={18} aria-hidden="true" /> : <Menu size={18} aria-hidden="true" />} Menu
          </button>
        )}

        <nav id="main-navigation" aria-label="Main navigation" data-open={menuOpen}>
          <ul className="nav-links">
            {isRescueOnly ? (
              <>
                <li>
                  <NavLink to="/rescue-dashboard" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                    <ShieldAlert size={18} />
                    <span>Rescue Command</span>
                  </NavLink>
                </li>
                <li>
                  <NavLink to="/my-rescue-requests" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                    <HeartHandshake size={18} />
                    <span>My Rescue Requests</span>
                  </NavLink>
                </li>
              </>
            ) : (
              <>
                <li>
                  <NavLink to="/map" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                    <MapPin size={18} />
                    <span>Live Map</span>
                  </NavLink>
                </li>
                
                <li>
                  <NavLink to="/report" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                    <PlusCircle size={18} />
                    <span>Report Animal</span>
                  </NavLink>
                </li>

                {isAuthenticated && !isAdmin && (
                  <li>
                    <NavLink to="/my-reports" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                      <FileText size={18} />
                      <span>My Cases</span>
                    </NavLink>
                  </li>
                )}

                {isAdmin && (
                  <>
                    <li>
                      <NavLink to="/rescue-dashboard" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                        <ShieldAlert size={18} />
                        <span>Rescue Command</span>
                      </NavLink>
                    </li>
                    <li>
                      <NavLink to="/admin" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                        <ShieldCheck size={18} />
                        <span>Admin Portal</span>
                      </NavLink>
                    </li>
                  </>
                )}
              </>
            )}

            {isAuthenticated ? (
              <>
                <li>
                  <NotificationBell />
                </li>
                <li>
                  <Link to="/profile" className="user-badge">
                    <User size={16} />
                    <span>{user?.full_name}</span>
                    <span className={`role-pill ${user?.role}`}>{user?.role?.toUpperCase()}</span>
                  </Link>
                </li>
                <li>
                  <button type="button" onClick={handleLogout} className="nav-item nav-logout">
                    <LogOut size={18} />
                    <span>Logout</span>
                  </button>
                </li>
              </>
            ) : (
              <>
                {pathname !== '/login' && <li>
                  <NavLink to="/login" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
                    <span>Sign In</span>
                  </NavLink>
                </li>}
                <li>
                  <Link to="/register" className="btn nav-join">
                    Join the network
                  </Link>
                </li>
              </>
            )}
          </ul>
        </nav>
      </div>
    </header>
  );
};

export default Navbar;

