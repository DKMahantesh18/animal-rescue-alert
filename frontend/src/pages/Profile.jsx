import React from 'react';
import { User, Mail, Phone, Shield, LogOut, Calendar } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import Button from '../components/common/Button';

const Profile = () => {
  const { user, logout } = useAuth();

  if (!user) return null;

  return (
    <div className="page-container" style={{ display: 'flex', justifyContent: 'center', paddingTop: '3rem' }}>
      <div className="card" style={{ width: '100%', maxWidth: 520, padding: '2.5rem' }}>
        <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
          <div style={{ width: 72, height: 72, borderRadius: '50%', background: 'var(--primary-light)', color: 'var(--primary)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', marginBottom: '1rem' }}>
            <User size={36} />
          </div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800 }}>{user.full_name}</h1>
          <span className={`role-pill ${user.role}`} style={{ marginTop: '0.4rem', display: 'inline-block' }}>
            {user.role} ACCOUNT
          </span>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', marginBottom: '2rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.85rem', background: 'var(--bg-main)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
            <Mail size={18} color="var(--primary)" />
            <div>
              <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 600 }}>Email Address</p>
              <p style={{ fontSize: '0.95rem', fontWeight: 700 }}>{user.email}</p>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.85rem', background: 'var(--bg-main)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
            <Phone size={18} color="var(--success)" />
            <div>
              <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 600 }}>Contact Phone</p>
              <p style={{ fontSize: '0.95rem', fontWeight: 700 }}>{user.phone || 'Not provided'}</p>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.85rem', background: 'var(--bg-main)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
            <Shield size={18} color="var(--warning)" />
            <div>
              <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 600 }}>Access Permission</p>
              <p style={{ fontSize: '0.95rem', fontWeight: 700 }}>
                {user.role === 'rescue_team' ? 'Rescue Command & Dispatch Access' : 'Standard Citizen Reporting Access'}
              </p>
            </div>
          </div>
        </div>

        <Button variant="danger" icon={LogOut} onClick={logout} style={{ width: '100%' }}>
          Sign Out of Account
        </Button>
      </div>
    </div>
  );
};

export default Profile;
