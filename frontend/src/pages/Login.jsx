import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, Eye, EyeOff, HeartHandshake, LockKeyhole, Mail, ShieldCheck, User } from 'lucide-react';
import Button from '../components/common/Button';
import { useAuth } from '../context/AuthContext';
import './Login.css';

const demoAccounts = [
  { label: 'Citizen', email: 'user@rescue.org', icon: User },
  { label: 'Rescue team', email: 'rescue@rescue.org', icon: HeartHandshake },
  { label: 'Admin', email: 'admin@rescue.org', icon: ShieldCheck },
];

const citizenFallbackPaths = ['/', '/login', '/admin', '/rescue-dashboard', '/my-rescue-requests'];

const Login = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const from = location.state?.from?.pathname || '/my-reports';

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!email.trim() || !password) {
      setError('Enter your email address and password.');
      return;
    }

    setLoading(true);
    setError('');
    try {
      const { user } = await login({ email: email.trim(), password });
      if (!user) {
        setError('The server did not return your account information.');
        return;
      }
      const role = String(user.role || '').toLowerCase();
      if (role === 'admin') {
        navigate('/admin', { replace: true });
      } else if (['rescue_team', 'rescueteam', 'rescue-team'].includes(role)) {
        navigate('/rescue-dashboard', { replace: true });
      } else {
        navigate(citizenFallbackPaths.includes(from) ? '/my-reports' : from, { replace: true });
      }
    } catch (requestError) {
      const response = requestError.response;
      const detail = response?.data?.detail;
      if (Array.isArray(detail)) {
        setError(detail.map((item) => item?.msg || 'Invalid input').join(', '));
      } else if (typeof detail === 'string') {
        setError(detail);
      } else if (!response || response.status >= 500) {
        setError('The rescue server is unavailable. Check that FastAPI is running on port 8000.');
      } else {
        setError('Check your email address and password and try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const fillDemoAccount = (demoEmail) => {
    setEmail(demoEmail);
    setPassword(demoEmail === 'admin@rescue.org' && import.meta.env.VITE_HOSTED_DEMO === 'true' ? '' : 'password123');
    setShowPassword(false);
    setError('');
  };

  return (
    <div className="login-scene">
      <div className="login-stage">
        <section className="login-feature" aria-labelledby="login-mission">
          <img
            className="login-feature__animals"
            src="/assets/rescue-animals.webp"
            width={1536}
            height={1024}
            alt="A dog, cat, goat, cow, and water buffalo"
            fetchPriority="high"
          />
          <div className="login-feature__orbit" aria-hidden="true" />
          <div className="login-feature__copy">
            <span className="login-feature__rule" aria-hidden="true" />
            <h1 id="login-mission">Every animal deserves <em>a second chance.</em></h1>
            <p>Report an animal in distress, let AI detect injuries in seconds, and connect with nearby rescue teams.</p>
          </div>
        </section>

        <section className="login-panel aurora-edge" aria-labelledby="login-title">
          <div className="login-panel__surface">
            <header className="login-panel__heading">
              <div className="login-panel__lock" aria-hidden="true"><LockKeyhole size={20} /></div>
              <h2 id="login-title">Welcome back.</h2>
              <p>Sign in to your rescue portal.</p>
            </header>

            {error && <p className="login-error" role="alert"><AlertCircle size={18} />{error}</p>}

            <form className="login-form" onSubmit={handleSubmit} aria-labelledby="login-title" aria-busy={loading}>
              <div className="login-field">
                <label htmlFor="login-email">Email address</label>
                <div className="login-field__control">
                  <Mail size={17} aria-hidden="true" />
                  <input id="login-email" name="email" type="email" autoComplete="username" placeholder="you@example.com" value={email} onChange={(event) => setEmail(event.target.value)} required />
                </div>
              </div>

              <div className="login-field">
                <label htmlFor="login-password">Password</label>
                <div className="login-field__control">
                  <LockKeyhole size={17} aria-hidden="true" />
                  <input id="login-password" name="password" type={showPassword ? 'text' : 'password'} autoComplete="current-password" placeholder="Enter your password" value={password} onChange={(event) => setPassword(event.target.value)} required />
                  <button type="button" className="login-field__toggle" aria-label={showPassword ? 'Hide password' : 'Show password'} onClick={() => setShowPassword(!showPassword)}>
                    {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                  </button>
                </div>
              </div>

              <Button type="submit" className="login-submit" loading={loading}>Sign in</Button>
            </form>

            <div className="login-demo">
              <p>Try a demo account</p>
              <div className="login-demo__choices">
                {demoAccounts.map(({ label, email: demoEmail, icon: Icon }) => (
                  <button key={demoEmail} type="button" disabled={loading} onClick={() => fillDemoAccount(demoEmail)}>
                    <Icon size={16} aria-hidden="true" />
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <p className="login-register">New to RescueAlert? <Link to="/register">Create an account</Link></p>
          </div>
        </section>
      </div>
    </div>
  );
};

export default Login;
