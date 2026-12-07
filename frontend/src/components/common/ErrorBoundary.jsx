import React from 'react';

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      errorMessage: error?.message || 'An unexpected UI error occurred.'
    };
  }

  componentDidCatch(error, errorInfo) {
    console.error('ErrorBoundary caught render error:', error, errorInfo);
  }

  handleReload = () => {
    this.setState({ hasError: false, errorMessage: '' });
    window.location.reload();
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="page-container" style={{ maxWidth: 640, marginTop: '3rem' }}>
          <div className="card" style={{ borderLeft: '4px solid var(--danger)', textAlign: 'center', padding: '2rem' }}>
            <h2 style={{ color: 'var(--danger)', marginBottom: '0.75rem' }}>
              Something went wrong displaying this view
            </h2>
            <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginBottom: '1.25rem' }}>
              {this.state.errorMessage}
            </p>
            <button type="button" className="btn btn-primary" onClick={this.handleReload}>
              Reload Dashboard
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
