import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Camera,
  MapPin,
  AlertCircle,
  Sparkles,
  CheckCircle,
  Loader,
  Cpu,
  RefreshCw,
  Compass,
  Edit3
} from 'lucide-react';
import Button from '../common/Button';
import RescueMap from '../map/RescueMap';
import InjuryImage from './InjuryImage';
import { reportService } from '../../services/reportService';
import { useLocation } from '../../hooks/useLocation';
import { ANIMAL_TYPES } from '../../utils/constants';

const MIN_INJURY_CONFIDENCE = 0.15;

const INJURY_STATUS = {
  possible: { label: 'Possible injury detected', color: '#92400e', border: '#fde68a' },
  low: { label: 'No Visible Injuries Detected', color: '#047857', border: '#a7f3d0' },
  unavailable: { label: 'Injury assessment unavailable', color: 'var(--text-muted)', border: 'var(--border)' },
};

const getInjuryMeta = (className) => {
  const norm = (className || '').toLowerCase();
  switch (norm) {
    case 'bleeding':
      return { color: '#ef4444', label: 'Bleeding', bg: 'rgba(239, 68, 68, 0.22)' };
    case 'cut':
      return { color: '#f97316', label: 'Cut / Laceration', bg: 'rgba(249, 115, 22, 0.22)' };
    case 'fracture':
      return { color: '#2563eb', label: 'Fracture / Trauma', bg: 'rgba(37, 99, 235, 0.22)' };
    case 'infection':
      return { color: '#8b5cf6', label: 'Infection / Lesion', bg: 'rgba(139, 92, 246, 0.22)' };
    default:
      return { color: '#dc2626', label: norm || 'Injury', bg: 'rgba(220, 38, 38, 0.22)' };
  }
};

const ReportForm = () => {
  const navigate = useNavigate();
  const { location, refreshLocation } = useLocation();

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [animalType, setAnimalType] = useState('Dog');
  const [address, setAddress] = useState('');
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);

  // Manual location state
  const [manualMode, setManualMode] = useState(false);
  const [manualLat, setManualLat] = useState('');
  const [manualLng, setManualLng] = useState('');
  const [showMapPicker, setShowMapPicker] = useState(false);

  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState('');
  const [aiResult, setAiResult] = useState(null);
  const analysisRequest = useRef(0);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const invalidSubject = aiResult?.status === 'invalid_subject';
  const detections = invalidSubject ? [] : (aiResult?.injury_detections ?? [])
    .filter(({ confidence }) => confidence >= MIN_INJURY_CONFIDENCE);
  let injuryLevel = 'unavailable';
  if (aiResult && !invalidSubject && aiResult.injury_assessment_available !== false) {
    injuryLevel = detections.length > 0 ? 'possible' : 'low';
  }
  const injuryStatus = INJURY_STATUS[injuryLevel];
  const canDispatch = !aiLoading && injuryLevel === 'possible';
  const injuryOverlays = detections.filter(({ box_normalized }) => box_normalized).map((detection) => ({
    box: detection.box_normalized,
    meta: getInjuryMeta(detection.class_name),
    confidenceDisplay: detection.confidence_pct ?? (detection.confidence * 100).toFixed(1),
  }));

  // Automatically populate address when reverse geocoded from GPS
  useEffect(() => {
    if (location.address && !address) {
      setAddress(location.address);
    }
  }, [location.address]);

  // If geolocation fails or permission is denied, automatically enable manual mode
  useEffect(() => {
    if (location.error && !manualMode) {
      setManualMode(true);
    }
  }, [location.error]);

  useEffect(() => {
    if (!file) return;
    const objectUrl = URL.createObjectURL(file);
    setPreview(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [file]);

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile) {
      analysisRequest.current += 1;
      setAiLoading(false);
      setFile(selectedFile);
      setPreview(null);
      setAiResult(null);
      setAiError('');
    }
  };

  const handleAnalyzeAI = async () => {
    if (!file) {
      setAiError('Please upload an image first.');
      return;
    }

    const request = ++analysisRequest.current;
    setAiLoading(true);
    setAiError('');
    setAiResult(null);
    try {
      const formData = new FormData();
      formData.append('file', file);
      const data = await reportService.classifyImage(formData);
      if (request !== analysisRequest.current) return;
      setAiResult(data);
      if (data.status !== 'invalid_subject' && data.animal_type) {
        setAnimalType(data.animal_type);
      }
    } catch (err) {
      if (request === analysisRequest.current) {
        setAiError(err.response?.data?.detail || 'Failed to analyze image with AI model. Please try again.');
      }
    } finally {
      if (request === analysisRequest.current) setAiLoading(false);
    }
  };

  const handleMapPinSelected = async ({ lat, lng }) => {
    setManualLat(lat.toString());
    setManualLng(lng.toString());
    setManualMode(true);

    try {
      const geo = await reportService.reverseGeocode(lat, lng);
      if (geo && geo.address) {
        setAddress(geo.address);
      }
    } catch (e) {
      // Non-blocking reverse geocode error
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!canDispatch || loading || successMsg) return;
    if (!title || !description) {
      setError('Please fill in title and incident description.');
      return;
    }

    // Determine final coordinates: manual input takes precedence if manualMode is active with values
    let finalLat = null;
    let finalLng = null;

    if (manualMode && manualLat !== '' && manualLng !== '') {
      finalLat = parseFloat(manualLat);
      finalLng = parseFloat(manualLng);
    } else if (location.latitude !== null && location.longitude !== null) {
      finalLat = location.latitude;
      finalLng = location.longitude;
    }

    if (finalLat === null || finalLng === null || isNaN(finalLat) || isNaN(finalLng)) {
      setError('Valid GPS coordinates are required. Please allow browser location or enter coordinates manually.');
      return;
    }

    if (finalLat < -90 || finalLat > 90 || finalLng < -180 || finalLng > 180) {
      setError('Coordinates out of range. Latitude must be between -90 and 90, Longitude between -180 and 180.');
      return;
    }

    const submittedAnalysis = analysisRequest.current;
    setLoading(true);
    setError('');

    try {
      const formData = new FormData();
      formData.append('title', title);
      formData.append('description', description);
      formData.append('animal_type', animalType);
      formData.append('latitude', finalLat);
      formData.append('longitude', finalLng);
      if (address) formData.append('address', address);
      if (file) formData.append('file', file);

      const created = await reportService.createReport(formData);
      setSuccessMsg(`Incident reported successfully! Report ID #${created.id} created.`);

      setTimeout(() => {
        navigate(`/reports/${created.id}`);
      }, 1500);
    } catch (err) {
      const data = err.response?.data;
      if (data?.status === 'invalid_subject') {
        if (analysisRequest.current === submittedAnalysis) setAiResult(data);
      } else {
        setError(data?.detail || 'Failed to submit report. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  // Determine which coordinates are currently in effect
  const activeLat = manualMode && manualLat !== '' ? parseFloat(manualLat) : location.latitude;
  const activeLng = manualMode && manualLng !== '' ? parseFloat(manualLng) : location.longitude;
  const hasCoordinates = activeLat !== null && activeLng !== null && !isNaN(activeLat) && !isNaN(activeLng);

  return (
    <div className="card" style={{ maxWidth: 740, margin: '0 auto' }}>
      <h2 style={{ fontSize: '1.4rem', fontWeight: 800, marginBottom: '0.4rem', color: 'var(--text-main)' }}>
        Report Animal in Distress
      </h2>
      <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginBottom: '1.5rem' }}>
        Provide incident details and photos below. The system automatically records exact GPS coordinates for emergency dispatch.
      </p>

      {error && (
        <div style={{ padding: '0.85rem', borderRadius: 'var(--radius-sm)', background: 'var(--danger-light)', color: 'var(--danger)', marginBottom: '1.25rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.9rem' }}>
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div style={{ padding: '0.85rem', borderRadius: 'var(--radius-sm)', background: 'var(--success-light)', color: 'var(--success)', marginBottom: '1.25rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.9rem', fontWeight: 600 }}>
          <CheckCircle size={18} />
          <span>{successMsg}</span>
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label className="form-label">Incident Headline *</label>
          <input
            type="text"
            className="form-input"
            placeholder="e.g. Injured stray dog near city park bench"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
          />
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }} className="form-group">
          <div>
            <label className="form-label">Animal Species</label>
            <select
              className="form-select"
              value={animalType}
              onChange={(e) => setAnimalType(e.target.value)}
            >
              {ANIMAL_TYPES.map((type) => (
                <option key={type.value} value={type.value}>
                  {type.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="form-label">Location Address / Landmark</label>
            <input
              type="text"
              className="form-input"
              placeholder={location.loading ? "Detecting your exact location..." : "e.g. Main Street, Near Community Hospital"}
              value={address}
              onChange={(e) => setAddress(e.target.value)}
            />
          </div>
        </div>

        {/* GPS Location & Coordinates Section */}
        <div className="form-group" style={{ padding: '1rem', background: 'var(--bg-main)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <span style={{ fontSize: '0.875rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <MapPin size={16} color="var(--primary)" />
              Incident Location Pin
            </span>

            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <button
                type="button"
                onClick={refreshLocation}
                disabled={location.loading}
                style={{
                  background: 'none',
                  border: 'none',
                  color: location.loading ? 'var(--text-muted)' : 'var(--primary)',
                  cursor: location.loading ? 'not-allowed' : 'pointer',
                  fontSize: '0.8rem',
                  fontWeight: 600,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.3rem'
                }}
              >
                <RefreshCw size={13} className={location.loading ? "animate-spin" : ""} />
                {location.loading ? 'Detecting GPS...' : 'Auto-Detect GPS'}
              </button>

              <button
                type="button"
                onClick={() => setManualMode(!manualMode)}
                style={{
                  background: manualMode ? '#e0e7ff' : '#f1f5f9',
                  border: '1px solid var(--border)',
                  color: manualMode ? '#3730a3' : '#475569',
                  cursor: 'pointer',
                  padding: '0.2rem 0.55rem',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: '0.78rem',
                  fontWeight: 600,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.3rem'
                }}
              >
                <Edit3 size={12} />
                {manualMode ? 'Using Manual Coords' : 'Enter Manually'}
              </button>

              <button
                type="button"
                onClick={() => setShowMapPicker(!showMapPicker)}
                style={{
                  background: showMapPicker ? '#ecfdf5' : '#f1f5f9',
                  border: '1px solid var(--border)',
                  color: showMapPicker ? '#065f46' : '#475569',
                  cursor: 'pointer',
                  padding: '0.2rem 0.55rem',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: '0.78rem',
                  fontWeight: 600,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.3rem'
                }}
              >
                <Compass size={12} />
                {showMapPicker ? 'Hide Map' : 'Pick on Map'}
              </button>
            </div>
          </div>

          {location.loading && (
            <p style={{ fontSize: '0.825rem', color: 'var(--primary)', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.4rem', margin: '0.4rem 0' }}>
              <Loader size={13} className="animate-spin" />
              Detecting your exact GPS coordinates...
            </p>
          )}

          {location.error && (
            <div style={{
              background: '#fffbeb',
              border: '1px solid #fde68a',
              borderRadius: 'var(--radius-sm)',
              padding: '0.5rem 0.75rem',
              margin: '0.5rem 0',
              fontSize: '0.825rem',
              color: '#b45309',
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem'
            }}>
              <AlertCircle size={15} color="#d97706" />
              <span>{location.error} You can enter coordinates below or click "Pick on Map".</span>
            </div>
          )}

          {/* Manual coordinate inputs */}
          {manualMode && (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginTop: '0.6rem', marginBottom: '0.5rem' }}>
              <div>
                <label style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', display: 'block', marginBottom: '0.2rem' }}>
                  Latitude (-90 to 90) *
                </label>
                <input
                  type="number"
                  step="any"
                  className="form-input"
                  placeholder="e.g. 15.1394"
                  value={manualLat}
                  onChange={(e) => setManualLat(e.target.value)}
                  style={{ padding: '0.4rem 0.6rem', fontSize: '0.85rem' }}
                />
              </div>

              <div>
                <label style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)', display: 'block', marginBottom: '0.2rem' }}>
                  Longitude (-180 to 180) *
                </label>
                <input
                  type="number"
                  step="any"
                  className="form-input"
                  placeholder="e.g. 76.9214"
                  value={manualLng}
                  onChange={(e) => setManualLng(e.target.value)}
                  style={{ padding: '0.4rem 0.6rem', fontSize: '0.85rem' }}
                />
              </div>
            </div>
          )}

          {/* Active coordinate status */}
          {hasCoordinates && (
            <div style={{ fontSize: '0.825rem', color: 'var(--text-muted)', marginTop: '0.4rem' }}>
              Current Coordinates: <strong style={{ color: 'var(--text-main)' }}>{activeLat.toFixed(5)}</strong>, <strong style={{ color: 'var(--text-main)' }}>{activeLng.toFixed(5)}</strong>
              <span style={{ marginLeft: '0.5rem', fontSize: '0.75rem', color: manualMode ? '#3730a3' : '#047857' }}>
                ({manualMode ? 'Manually specified' : 'Browser GPS'})
              </span>
            </div>
          )}

          {/* Interactive Map Picker */}
          {showMapPicker && (
            <div style={{ marginTop: '0.75rem', height: 260, borderRadius: 'var(--radius-sm)', overflow: 'hidden', border: '1px solid var(--border)' }}>
              <RescueMap
                selectable={true}
                selectedLocation={hasCoordinates ? { lat: activeLat, lng: activeLng } : null}
                onSelectLocation={handleMapPinSelected}
                height="100%"
              />
            </div>
          )}
        </div>

        <div className="form-group">
          <label className="form-label">Incident Description & Health Condition *</label>
          <textarea
            className="form-textarea"
            rows="4"
            placeholder="Describe injuries, behavior, surrounding dangers, or accessibility..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            required
          ></textarea>
        </div>

        <div className="form-group">
          <label className="form-label">Photo Upload & AI Classification</label>
          <div style={{ border: '2px dashed var(--border)', borderRadius: 'var(--radius-sm)', padding: '1.5rem', textAlign: 'center', background: 'white', cursor: 'pointer' }}>
            <input
              type="file"
              accept="image/*"
              onChange={handleFileChange}
              id="file-upload"
              style={{ display: 'none' }}
            />
            <label htmlFor="file-upload" style={{ cursor: 'pointer', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.5rem' }}>
              <Camera size={32} color="var(--text-muted)" />
              <span style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--primary)' }}>
                {file ? `Selected: ${file.name}` : 'Click to upload incident photo'}
              </span>
              <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Supports JPG, PNG, WEBP up to 10MB</span>
            </label>
          </div>

          {preview && (
            <div style={{ marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '0.85rem', padding: '1rem', background: '#f8fafc', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
              {/* Header & Re-Analyze Action */}
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
                <div>
                  <span style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--text-main)', display: 'block' }}>
                    {file?.name || 'Attached Incident Image'}
                  </span>
                  {!invalidSubject && (
                    <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                      {aiResult ? 'AI Species & Injury Analysis Complete' : 'Ready for AI Species & Injury Analysis'}
                    </span>
                  )}
                </div>

                <Button
                  type="button"
                  variant="secondary"
                  onClick={handleAnalyzeAI}
                  loading={aiLoading}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.4rem',
                    background: 'linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%)',
                    color: 'var(--primary)',
                    borderColor: '#bfdbfe',
                    fontWeight: 700
                  }}
                >
                  {aiLoading ? (
                    <>
                      <Loader size={16} className="animate-spin" />
                      Analyzing with AI...
                    </>
                  ) : (
                    <>
                      <Sparkles size={16} color="var(--primary)" />
                      {aiResult ? 'Re-Analyze with AI' : 'Analyze with AI'}
                    </>
                  )}
                </Button>
              </div>

              <InjuryImage src={preview} detections={injuryOverlays} />

              {invalidSubject && (
                <div role="alert" style={{
                  display: 'flex', alignItems: 'flex-start', gap: '0.5rem', padding: '0.75rem',
                  borderRadius: 'var(--radius-sm)', border: '1px solid #fde68a',
                  background: '#fffbeb', color: '#92400e', fontSize: '0.85rem',
                }}>
                  <AlertCircle size={18} aria-hidden="true" style={{ flexShrink: 0 }} />
                  <div>
                    <strong>This system only analyzes domestic and urban animals.</strong>
                    <div>{aiResult.message}</div>
                  </div>
                </div>
              )}

              {/* Injury Legend Badges */}
              {detections.length > 0 && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem', justifyContent: 'center' }}>
                  {detections.map((d, i) => {
                    const meta = getInjuryMeta(d.class_name);
                    return (
                      <span
                        key={i}
                        style={{
                          fontSize: '0.75rem',
                          fontWeight: 700,
                          padding: '0.2rem 0.6rem',
                          borderRadius: 'var(--radius-full)',
                          background: `${meta.color}18`,
                          color: meta.color,
                          border: `1px solid ${meta.color}50`,
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.35rem'
                        }}
                      >
                        <span style={{ width: 8, height: 8, borderRadius: '50%', background: meta.color }} />
                        {meta.label}: {d.confidence_pct ?? (d.confidence * 100).toFixed(1)}%
                      </span>
                    );
                  })}
                </div>
              )}

              {aiError && (
                <div style={{ padding: '0.65rem 0.85rem', borderRadius: 'var(--radius-sm)', background: 'var(--danger-light)', color: 'var(--danger)', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.85rem' }}>
                  <AlertCircle size={16} />
                  <span>{aiError}</span>
                </div>
              )}

              {/* Detailed Dual-Model AI Diagnostic Cards */}
              {aiResult && !invalidSubject && (
                <div style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
                  gap: '0.85rem'
                }}>
                  {/* Model 1: Species Classifier */}
                  <div style={{
                    padding: '0.9rem',
                    borderRadius: 'var(--radius-sm)',
                    background: 'white',
                    border: '1px solid #bfdbfe',
                    boxShadow: 'var(--shadow-sm)'
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.6rem', borderBottom: '1px solid var(--border)', paddingBottom: '0.4rem' }}>
                      <span style={{ fontSize: '0.82rem', fontWeight: 800, color: 'var(--primary)', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                        <Cpu size={15} />
                        1. Species Identification
                      </span>
                      <span style={{
                        fontSize: '0.68rem',
                        fontWeight: 700,
                        padding: '0.15rem 0.45rem',
                        borderRadius: 'var(--radius-full)',
                        background: '#ecfdf5',
                        color: '#047857',
                        border: '1px solid #a7f3d0'
                      }}>
                        MobileNetV2 (12 Classes)
                      </span>
                    </div>

                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Identified Species:</span>
                        <span style={{ fontSize: '0.98rem', fontWeight: 800, color: 'var(--text-main)' }}>
                          {aiResult.predicted_species || aiResult.animal_type || 'N/A'}
                        </span>
                      </div>
                      {(aiResult.species_confidence !== undefined || aiResult.confidence !== undefined) && (
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                          <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Model Confidence:</span>
                          <span style={{ fontSize: '0.9rem', fontWeight: 800, color: 'var(--primary)' }}>
                            {((aiResult.species_confidence || aiResult.confidence) * 100).toFixed(1)}%
                          </span>
                        </div>
                      )}
                      <span style={{ fontSize: '0.70rem', color: 'var(--text-muted)', fontStyle: 'italic', marginTop: '0.2rem' }}>
                        Species identification probability across 12 domestic & urban species.
                      </span>
                    </div>
                  </div>

                  {/* Model 2: Injury Detection */}
                  <div style={{
                    padding: '0.9rem',
                    borderRadius: 'var(--radius-sm)',
                    background: 'white',
                    border: `1px solid ${injuryStatus.border}`,
                    boxShadow: 'var(--shadow-sm)'
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.6rem', borderBottom: '1px solid var(--border)', paddingBottom: '0.4rem' }}>
                      <span style={{ fontSize: '0.82rem', fontWeight: 800, color: injuryStatus.color, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                        <Sparkles size={15} />
                        2. Injury Detection & Localization
                      </span>
                      <span style={{
                        fontSize: '0.68rem',
                        fontWeight: 700,
                        padding: '0.15rem 0.45rem',
                        borderRadius: 'var(--radius-full)',
                        background: 'var(--bg-main)',
                        color: injuryStatus.color,
                        border: `1px solid ${injuryStatus.border}`
                      }}>
                        YOLOv8 Detector
                      </span>
                    </div>

                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                      <div role="status" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.3rem' }}>
                        <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Injury status</span>
                        <span style={{
                          fontSize: '0.92rem',
                          fontWeight: 800,
                          color: injuryStatus.color
                        }}>
                          {injuryStatus.label}
                        </span>
                      </div>

                      {injuryLevel === 'unavailable' && (
                        <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>{aiResult.injury_message}</span>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {!aiResult && (
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            {aiLoading ? 'Analyzing the photo for visible injuries…' : 'Upload and analyze a photo to check for visible injuries before dispatch.'}
          </p>
        )}
        <Button
          type="submit"
          loading={loading}
          disabled={!canDispatch || Boolean(successMsg)}
          style={{
            width: '100%',
            marginTop: '0.5rem',
            opacity: !canDispatch || successMsg ? 0.55 : 1,
          }}
        >
          Dispatch Emergency Report
        </Button>
      </form>
    </div>
  );
};

export default ReportForm;
