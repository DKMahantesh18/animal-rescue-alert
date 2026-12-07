import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Camera, HeartHandshake, MapPin, PlusCircle } from 'lucide-react';
import ReportCard from '../components/reports/ReportCard';
import RescueMap from '../components/map/RescueMap';
import Loader from '../components/common/Loader';
import { reportService } from '../services/reportService';
import { rescueService } from '../services/rescueService';
import './Home.css';

const metrics = [
  ['total_reports', 'Incidents reported'],
  ['pending_emergencies', 'Awaiting dispatch'],
  ['rescued_count', 'Animals rescued'],
  ['active_teams', 'Active rescue teams'],
];

const reportingSteps = [
  { icon: Camera, title: 'Document what you see', body: 'Describe the animal and add a photo if you can take one safely.' },
  { icon: MapPin, title: 'Pin the location', body: 'Share the animal’s location and a nearby landmark to help responders find it.' },
  { icon: HeartHandshake, title: 'Follow the response', body: 'Open your case to see when a team accepts the report and updates its progress.' },
];

const Home = () => {
  const [reports, setReports] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [reportsFailed, setReportsFailed] = useState(false);

  useEffect(() => {
    let active = true;
    const fetchData = async () => {
      const [reportsResult, statsResult] = await Promise.allSettled([
        reportService.getReports(),
        rescueService.getDashboardStats(),
      ]);
      if (!active) return;
      if (reportsResult.status === 'fulfilled') {
        setReports(reportsResult.value);
      } else {
        setReportsFailed(true);
      }
      if (statsResult.status === 'fulfilled') setStats(statsResult.value);
      setLoading(false);
    };
    fetchData();
    return () => { active = false; };
  }, []);

  return (
    <div className="page-container home-page">
      <section className="home-hero aurora-edge" aria-labelledby="home-title">
        <div className="home-hero__content">
          <h1 id="home-title">Help is closer<br /><em>than you think.</em></h1>
          <p>Report a stray or injured animal, share its location with local rescue teams, and follow the response.</p>
          <div className="home-hero__actions">
            <Link to="/report" className="btn home-hero__primary"><PlusCircle size={18} /> Report an animal</Link>
            <Link to="/map" className="btn home-hero__secondary"><MapPin size={18} /> Explore the live map</Link>
          </div>
        </div>
      </section>

      {stats && (
        <section className="home-metrics" aria-label="Rescue activity">
          <dl>
            {metrics.map(([key, label]) => (
              <div key={key}>
                <dt>{label}</dt>
                <dd>{stats[key] ?? '—'}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      <div className="home-map-layout home-reveal">
        <section className="home-map" aria-labelledby="home-map-title">
          <div className="home-section-heading">
            <h2 id="home-map-title">Live emergency map</h2>
            <Link to="/map" className="home-text-link">Open full map</Link>
          </div>
          <div className="home-map__frame">
            <RescueMap reports={reports} />
          </div>
        </section>

        <aside className="home-guide" aria-labelledby="home-guide-title">
          <h2 id="home-guide-title">Make a report</h2>
          <ul>
            {reportingSteps.map(({ icon: Icon, title, body }) => (
              <li key={title}>
                <Icon size={19} aria-hidden="true" />
                <div><h3>{title}</h3><p>{body}</p></div>
              </li>
            ))}
          </ul>
          <Link to="/report" className="home-text-link">Start a report</Link>
        </aside>
      </div>

      <section className="home-reveal" aria-labelledby="home-alerts-title">
        <div className="home-section-heading">
          <h2 id="home-alerts-title">Recent incident alerts</h2>
        </div>
        {loading ? (
          <Loader label="Loading active rescue reports..." />
        ) : reportsFailed ? (
          <p className="home-empty" role="status">Recent reports are temporarily unavailable.</p>
        ) : reports.length === 0 ? (
          <p className="home-empty">No incidents have been reported yet.</p>
        ) : (
          <div className="grid-3">
            {reports.slice(0, 6).map((report) => <ReportCard key={report.id} report={report} />)}
          </div>
        )}
      </section>
    </div>
  );
};

export default Home;
