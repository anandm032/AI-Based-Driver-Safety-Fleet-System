import { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Clock,
  CreditCard,
  Flag,
  LogOut,
  Play,
  ShieldAlert,
  Upload,
  Wine,
} from 'lucide-react';
import { apiRequest } from '@/lib/apiClient';

interface TerminalVehicle {
  id: number;
  vehicle_code: string;
  registration_number: string;
  make: string;
  model: string;
  status: string;
}

interface BoundSession {
  driver: {
    id: number;
    driver_code: string;
    full_name: string;
    license_number: string;
    total_km: number;
    current_score: number;
  };
  vehicle: {
    id: number;
    vehicle_code: string;
    registration_number: string;
    make: string;
    model: string;
  };
  assignment_id: number;
  journey_id: number;
  journey_status: string;
}

type Stage = 'scan_id' | 'alcohol_check' | 'active_journey' | 'finish_verify' | 'completed_summary';

export function DriverTerminalPage() {
  const [stage, setStage] = useState<Stage>('scan_id');
  const [vehicles, setVehicles] = useState<TerminalVehicle[]>([]);
  const [driverIdentifier, setDriverIdentifier] = useState('DRV-0002');
  const [uploadedIdPreview, setUploadedIdPreview] = useState<string | null>(null);
  const [uploadedIdName, setUploadedIdName] = useState<string | null>(null);
  const [selectedVehicleReg, setSelectedVehicleReg] = useState('KL-07-CD-4521');
  const [startLocation, setStartLocation] = useState('Kochi Main Terminal');

  const [session, setSession] = useState<BoundSession | null>(null);
  const [liveScore, setLiveScore] = useState<number>(100);
  const [alcoholResult, setAlcoholResult] = useState<'none' | 'pass' | 'failed'>('none');
  const [ownerAlertBanner, setOwnerAlertBanner] = useState<string | null>(null);
  const [webcamActive, setWebcamActive] = useState(false);
  const [webcamError, setWebcamError] = useState<string | null>(null);
  const [periodicPromptOpen, setPeriodicPromptOpen] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [detectedEvents, setDetectedEvents] = useState<Array<{ time: string; label: string; score: number }>>([]);

  // Stage 4 closing verification
  const [closingIdInput, setClosingIdInput] = useState('');
  const [closingFileName, setClosingFileName] = useState<string | null>(null);
  const [endLocation, setEndLocation] = useState('Thrissur Hub');
  const [tripKmInput, setTripKmInput] = useState('42.5');
  const [summary, setSummary] = useState<{
    driver_code: string;
    full_name: string;
    trip_distance_km: number;
    total_km: number;
    final_score: number;
  } | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [autoScanEnabled, setAutoScanEnabled] = useState(true);
  const [scanMode, setScanMode] = useState<'auto' | 'phone_usage' | 'seatbelt' | 'smoking' | 'drowsiness'>('auto');
  const [lastFrameStatus, setLastFrameStatus] = useState<string>('Waiting for live webcam frames?');
  const streamRef = useRef<MediaStream | null>(null);

  useEffect(() => {
    apiRequest<TerminalVehicle[]>('/terminal/vehicles', { auth: false })
      .then((rows) => {
        setVehicles(rows);
        if (rows.length > 0 && !rows.some((v) => v.registration_number === selectedVehicleReg)) {
          setSelectedVehicleReg(rows[0].registration_number);
        }
      })
      .catch(() => {});
  }, []);

  // Stream webcam frames every 2.5s to /api/terminal/analyze-frame for automatic YOLO + OpenCV detection
  useEffect(() => {
    if (stage !== 'active_journey' || !webcamActive || !autoScanEnabled || !session) return;

    let cancelled = false;
    const scanFrame = async () => {
      if (cancelled) return;
      const video = videoRef.current;
      if (!video || video.readyState < 2) {
        setLastFrameStatus('Waiting for video stream readyState...');
        return;
      }
      if (!canvasRef.current) {
        canvasRef.current = document.createElement('canvas');
      }
      const canvas = canvasRef.current;
      canvas.width = 640;
      canvas.height = 360;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const imageBase64 = canvas.toDataURL('image/jpeg', 0.75);

      try {
        setLastFrameStatus('Scanning live frame...');
        const res = await apiRequest<{
          faces_detected: number;
          eyes_detected: number;
          yolo_objects?: string[];
          violation_detected: string | null;
          violation_created: boolean;
          reason: string;
          updated_score: number;
        }>('/terminal/analyze-frame', {
          method: 'POST',
          auth: false,
          body: {
            driver_id: session.driver.id,
            vehicle_id: session.vehicle.id,
            journey_id: session.journey_id,
            image_base64: imageBase64,
            focus_mode: scanMode,
          },
        });

        if (cancelled) return;
        const objs = res.yolo_objects && res.yolo_objects.length > 0 ? ` | YOLO: ${res.yolo_objects.join(', ')}` : '';
        setLastFrameStatus(
          `Faces: ${res.faces_detected} | Eyes: ${res.eyes_detected}${objs} ? ${res.reason}`,
        );
        if (res.violation_created && res.violation_detected) {
          setLiveScore(res.updated_score);
          setOwnerAlertBanner(
            `AUTO-DETECTED VIOLATION: ${res.violation_detected} ? Score updated to ${res.updated_score}/100`,
          );
          setDetectedEvents((prev) => [
            {
              time: new Date().toLocaleTimeString(),
              label: `Auto AI: ${res.violation_detected}`,
              score: res.updated_score,
            },
            ...prev,
          ]);
        }
      } catch (err: unknown) {
        if (!cancelled) {
          const msg = err instanceof Error ? err.message : String(err);
          setLastFrameStatus(`Frame scan error: ${msg}`);
        }
      }
    };

    const initialTimer = window.setTimeout(scanFrame, 800);
    const interval = window.setInterval(scanFrame, 2500);
    return () => {
      cancelled = true;
      window.clearTimeout(initialTimer);
      window.clearInterval(interval);
    };
  }, [stage, webcamActive, autoScanEnabled, scanMode, session]);

  // Manage laptop webcam lifecycle when in active_journey
  useEffect(() => {
    if (stage !== 'active_journey') {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      setWebcamActive(false);
      return;
    }

    let cancelled = false;
    navigator.mediaDevices
      ?.getUserMedia({ video: true, audio: false })
      .then((stream) => {
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
        setWebcamActive(true);
        setWebcamError(null);
      })
      .catch(() => {
        setWebcamError('Laptop camera permission denied or unavailable ? simulation triggers remain active.');
      });

    const timer = window.setInterval(() => {
      setElapsedSeconds((s) => {
        const next = s + 1;
        // 2 hours = 7200s in production
        if (next > 0 && next % 7200 === 0) {
          setPeriodicPromptOpen(true);
        }
        return next;
      });
    }, 1000);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    };
  }, [stage]);

  const handleIdFileUpload = (file: File | undefined, isClosing = false) => {
    if (!file) return;
    // Extract DRV-XXXX or license pattern from filename if present
    const match = file.name.toUpperCase().match(/(DRV-\d+|[A-Z]{2}\d{2}-\d{4}-\d+)/);
    if (isClosing) {
      setClosingFileName(file.name);
      if (match) setClosingIdInput(match[1]);
      else if (session) setClosingIdInput(session.driver.driver_code);
    } else {
      setUploadedIdName(file.name);
      if (match) setDriverIdentifier(match[1]);
      if (file.type.startsWith('image/')) {
        setUploadedIdPreview(URL.createObjectURL(file));
      } else {
        setUploadedIdPreview(null);
      }
    }
  };

  // Step 1 ? Step 2
  const handleBindDriver = async () => {
    setError(null);
    setBusy(true);
    try {
      const bound = await apiRequest<BoundSession>('/terminal/bind-and-init', {
        method: 'POST',
        auth: false,
        body: {
          driver_identifier: driverIdentifier,
          vehicle_registration: selectedVehicleReg,
          start_location: startLocation,
        },
      });
      setSession(bound);
      setLiveScore(bound.driver.current_score);
      setAlcoholResult('none');
      setOwnerAlertBanner(null);
      setStage('alcohol_check');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Driver ID verification failed');
    } finally {
      setBusy(false);
    }
  };

  // Step 2: Alcohol test simulation / reading
  const handleAlcoholTest = async (result: 'pass' | 'failed') => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      await apiRequest('/terminal/alcohol-screening', {
        method: 'POST',
        auth: false,
        body: {
          driver_id: session.driver.id,
          journey_id: session.journey_id,
          result,
          raw_reading: result === 'pass' ? 0.01 : 0.14,
          notes: `Pre-trip cabin sensor screening: ${result}`,
        },
      });
      setAlcoholResult(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to record alcohol screening');
    } finally {
      setBusy(false);
    }
  };

  // Step 2 ? Step 3: Start Journey (alerts owner if alcohol test skipped)
  const handleStartJourney = async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const res = await apiRequest<{
        journey_id: number;
        status: string;
        owner_alerts_count: number;
        latest_alert: string | null;
      }>('/terminal/start-journey', {
        method: 'POST',
        auth: false,
        body: { journey_id: session.journey_id, start_location: startLocation },
      });
      if (res.latest_alert) {
        setOwnerAlertBanner(`OWNER ALERT SENT: ${res.latest_alert}`);
      }
      setElapsedSeconds(0);
      setDetectedEvents([]);
      setStage('active_journey');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start journey');
    } finally {
      setBusy(false);
    }
  };

  // Step 3: Record webcam/telemetry violation & update score
  const handleTriggerViolation = async (
    violationType: string,
    severity: 'minor' | 'major' | 'critical',
    label: string,
  ) => {
    if (!session) return;
    setBusy(true);
    try {
      const res = await apiRequest<{ updated_score: number }>('/terminal/violation', {
        method: 'POST',
        auth: false,
        body: {
          driver_id: session.driver.id,
          vehicle_id: session.vehicle.id,
          journey_id: session.journey_id,
          violation_type: violationType,
          severity,
          confidence: 0.95,
          source: violationType === 'overspeed' ? 'gps' : 'camera',
          description: `${label} detected by In-Vehicle Monitor`,
        },
      });
      setLiveScore(res.updated_score);
      setOwnerAlertBanner(`OWNER ALERT SENT: ${label} detected ? Score updated to ${res.updated_score}/100`);
      setDetectedEvents((prev) => [
        { time: new Date().toLocaleTimeString(), label, score: res.updated_score },
        ...prev,
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to log violation');
    } finally {
      setBusy(false);
    }
  };

  const handleMidJourneyAlcohol = async (completed: boolean) => {
    if (!session) return;
    setBusy(true);
    try {
      if (completed) {
        await apiRequest('/terminal/alcohol-screening', {
          method: 'POST',
          auth: false,
          body: {
            driver_id: session.driver.id,
            journey_id: session.journey_id,
            result: 'pass',
            raw_reading: 0.01,
            notes: '2-hour periodic alcohol check passed',
          },
        });
        setOwnerAlertBanner('2-hour periodic alcohol check passed ? journey continues normally.');
      } else {
        const res = await apiRequest<{ message: string }>(
          `/terminal/periodic-alcohol-missed?journey_id=${session.journey_id}`,
          { method: 'POST', auth: false },
        );
        setOwnerAlertBanner(`OWNER ALERT SENT: ${res.message}`);
      }
      setPeriodicPromptOpen(false);
    } finally {
      setBusy(false);
    }
  };

  // Step 4: Verify closing Driver ID, save mileage, unlink & logout
  const handleFinishAndLogout = async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const res = await apiRequest<{
        driver_code: string;
        full_name: string;
        trip_distance_km: number;
        total_km: number;
        final_score: number;
      }>('/terminal/finish-and-logout', {
        method: 'POST',
        auth: false,
        body: {
          journey_id: session.journey_id,
          opening_driver_code: session.driver.driver_code,
          closing_driver_identifier: closingIdInput,
          end_location: endLocation,
          simulated_distance_km: parseFloat(tripKmInput) || 25.0,
        },
      });
      setSummary(res);
      setStage('completed_summary');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Closing ID verification failed');
    } finally {
      setBusy(false);
    }
  };

  const resetTerminal = () => {
    setSession(null);
    setUploadedIdPreview(null);
    setUploadedIdName(null);
    setClosingFileName(null);
    setClosingIdInput('');
    setOwnerAlertBanner(null);
    setError(null);
    setStage('scan_id');
  };

  return (
    <div className="space-y-6">
      {/* Progress Bar */}
      <div className="grid grid-cols-4 gap-2 rounded-xl border border-slate-200 bg-white p-3 text-xs font-medium shadow-xs">
        {[
          { key: 'scan_id', label: '1. Scan Driver ID' },
          { key: 'alcohol_check', label: '2. Alcohol Screening' },
          { key: 'active_journey', label: '3. Active Journey & Cam' },
          { key: 'finish_verify', label: '4. Verify ID & Logout' },
        ].map((step) => (
          <div
            key={step.key}
            className={`rounded-lg px-3 py-2 text-center ${
              stage === step.key
                ? 'bg-blue-600 text-white'
                : 'bg-slate-100 text-slate-600'
            }`}
          >
            {step.label}
          </div>
        ))}
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {ownerAlertBanner && (
        <div className="flex items-center gap-2.5 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm font-medium text-amber-900">
          <ShieldAlert className="h-5 w-5 shrink-0 text-amber-600" />
          <span>{ownerAlertBanner}</span>
        </div>
      )}

      {/* STAGE 1: DRIVER UPLOADS / SCANS ID & LINKS VEHICLE */}
      {stage === 'scan_id' && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
          <div className="flex items-center gap-2.5">
            <CreditCard className="h-5 w-5 text-blue-600" />
            <div>
              <h2 className="text-lg font-semibold text-slate-900">Step 1: Scan / Upload Commercial Driver ID</h2>
              <p className="text-sm text-slate-500">
                Upload your Driver ID card (prototype) or enter your Driver ID / License Number to bind with this vehicle.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            <div className="space-y-3 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
              <label className="flex cursor-pointer flex-col items-center justify-center gap-2 py-4 text-center">
                <Upload className="h-7 w-7 text-blue-600" />
                <span className="text-sm font-medium text-slate-800">
                  {uploadedIdName ? `Uploaded: ${uploadedIdName}` : 'Upload Commercial Driver ID Card'}
                </span>
                <span className="text-xs text-slate-500">PNG, JPG, or ID file (e.g. DRV-0002.png)</span>
                <input
                  type="file"
                  accept="image/*,.pdf,.txt"
                  className="hidden"
                  onChange={(e) => handleIdFileUpload(e.target.files?.[0], false)}
                />
              </label>
              {uploadedIdPreview && (
                <img
                  src={uploadedIdPreview}
                  alt="Uploaded Driver ID"
                  className="mx-auto max-h-32 rounded-lg border border-slate-200 object-contain"
                />
              )}
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Commercial Driver ID / License Number
                </label>
                <input
                  type="text"
                  value={driverIdentifier}
                  onChange={(e) => setDriverIdentifier(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono uppercase"
                  placeholder="DRV-0002 or KL07-2026-8841"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700">Vehicle Number</label>
                {vehicles.length > 0 ? (
                  <select
                    value={selectedVehicleReg}
                    onChange={(e) => setSelectedVehicleReg(e.target.value)}
                    className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {vehicles.map((v) => (
                      <option key={v.id} value={v.registration_number}>
                        {v.registration_number} ? {v.make} {v.model} ({v.status})
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    type="text"
                    value={selectedVehicleReg}
                    onChange={(e) => setSelectedVehicleReg(e.target.value)}
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono uppercase"
                  />
                )}
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700">Origin / Terminal</label>
                <input
                  type="text"
                  value={startLocation}
                  onChange={(e) => setStartLocation(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
          </div>

          <button
            onClick={handleBindDriver}
            disabled={busy || !driverIdentifier.trim()}
            className="w-full rounded-lg bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {busy ? 'Verifying ID & Linking Vehicle?' : 'Verify Driver ID & Link Vehicle ? Proceed to Alcohol Check'}
          </button>
        </div>
      )}

      {/* STAGE 2: PRE-TRIP ALCOHOL SCREENING GATE */}
      {stage === 'alcohol_check' && session && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
            <div className="flex items-center gap-2.5">
              <Wine className="h-5 w-5 text-blue-600" />
              <div>
                <h2 className="text-lg font-semibold text-slate-900">Step 2: Pre-Trip Alcohol Screening</h2>
                <p className="text-sm text-slate-500">
                  Bound: <span className="font-semibold text-slate-800">{session.driver.full_name} ({session.driver.driver_code})</span> ?{' '}
                  <span className="font-mono font-semibold text-slate-800">{session.vehicle.registration_number}</span>
                </p>
              </div>
            </div>
            <span className="rounded-lg bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
              Current Score: {liveScore} / 100
            </span>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-5 space-y-4">
            <p className="text-sm text-slate-700">
              Blow into the cabin MQ-3 alcohol sensor. In prototype mode without hardware attached, simulate the sensor reading below:
            </p>
            <div className="flex flex-wrap gap-3">
              <button
                onClick={() => handleAlcoholTest('pass')}
                disabled={busy}
                className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-emerald-700"
              >
                <CheckCircle2 className="h-4 w-4" /> Complete Alcohol Test (Pass ? 0.01)
              </button>
              <button
                onClick={() => handleAlcoholTest('failed')}
                disabled={busy}
                className="inline-flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-red-700"
              >
                <AlertTriangle className="h-4 w-4" /> Simulate Alcohol Detected (Fail ? 0.14)
              </button>
            </div>

            {alcoholResult !== 'none' && (
              <p className={`text-sm font-semibold ${alcoholResult === 'pass' ? 'text-emerald-700' : 'text-red-700'}`}>
                Sensor Screening Result: {alcoholResult.toUpperCase()}
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <button
              onClick={handleStartJourney}
              disabled={busy}
              className={`inline-flex items-center gap-2 rounded-lg px-5 py-3 text-sm font-semibold text-white ${
                alcoholResult === 'pass'
                  ? 'bg-blue-600 hover:bg-blue-700'
                  : 'bg-amber-600 hover:bg-amber-700'
              }`}
            >
              <Play className="h-4 w-4" />
              {alcoholResult === 'pass'
                ? 'Start Journey (Open Webcam Monitor)'
                : 'Start Journey WITHOUT Alcohol Pass (Sends Owner Alert)'}
            </button>
          </div>
        </div>
      )}

      {/* STAGE 3: ACTIVE JOURNEY + LIVE WEBCAM + PERIODIC ALCOHOL CHECK */}
      {stage === 'active_journey' && session && (
        <div className="space-y-5">
          {periodicPromptOpen && (
            <div className="rounded-xl border-2 border-amber-400 bg-amber-50 p-5 shadow-md space-y-3">
              <div className="flex items-center gap-2 text-amber-900 font-semibold">
                <Clock className="h-5 w-5 text-amber-600" />
                <span>Periodic Mid-Journey Alcohol Check Required!</span>
              </div>
              <p className="text-sm text-amber-800">
                Complete your scheduled mid-journey alcohol screening now, or skip to dispatch an immediate alert to the vehicle owner.
              </p>
              <div className="flex flex-wrap gap-3">
                <button
                  onClick={() => handleMidJourneyAlcohol(true)}
                  className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700"
                >
                  Complete Periodic Check (Pass)
                </button>
                <button
                  onClick={() => handleMidJourneyAlcohol(false)}
                  className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
                >
                  Skip Check (Alert Vehicle Owner)
                </button>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            {/* Live Laptop Webcam Box */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 font-semibold text-slate-900">
                  <Camera className="h-4 w-4 text-blue-600" />
                  <span>In-Cabin Webcam Monitor ({webcamActive ? 'LIVE' : 'Standby'})</span>
                </div>
                <span className="font-mono text-xs text-slate-500">
                  Trip Timer: {Math.floor(elapsedSeconds / 60)}m {elapsedSeconds % 60}s
                </span>
              </div>

              <div className="relative aspect-video overflow-hidden rounded-lg bg-slate-900">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className="h-full w-full object-cover"
                />
                {!webcamActive && (
                  <div className="absolute inset-0 flex items-center justify-center p-4 text-center text-xs text-slate-300">
                    {webcamError ?? 'Requesting laptop webcam access?'}
                  </div>
                )}
              </div>

              <div className="space-y-2 pt-1">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 p-2.5 border border-slate-200">
                    <span className="text-xs font-medium text-slate-700">
                      Auto Frame Scan ({autoScanEnabled ? 'ON ? every 2.5s' : 'PAUSED'})
                    </span>
                    <div className="flex items-center gap-2">
                      <select
                        value={scanMode}
                        onChange={(e) => setScanMode(e.target.value as typeof scanMode)}
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                      >
                        <option value="auto">Auto (YOLO Phone + Eyes/Face)</option>
                        <option value="phone_usage">Inspect: Phone Usage</option>
                        <option value="seatbelt">Inspect: No Seatbelt</option>
                        <option value="smoking">Inspect: Smoking</option>
                        <option value="drowsiness">Inspect: Drowsiness</option>
                      </select>
                      <button
                        type="button"
                        onClick={() => setAutoScanEnabled((v) => !v)}
                        className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700"
                      >
                        {autoScanEnabled ? 'Pause' : 'Resume'}
                      </button>
                    </div>
                  </div>
                  <p className="text-[11px] font-mono text-slate-500">{lastFrameStatus}</p>

                <div className="text-xs font-medium text-slate-500">
                  Simulate In-Cabin AI / Sensor Violation Detection:
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => handleTriggerViolation('phone_usage', 'major', 'Mobile Phone Usage')}
                    disabled={busy}
                    className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-100"
                  >
                    + Phone Usage (-15)
                  </button>
                  <button
                    onClick={() => handleTriggerViolation('seatbelt', 'major', 'Seatbelt Violation')}
                    disabled={busy}
                    className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-100"
                  >
                    + No Seatbelt (-15)
                  </button>
                  <button
                    onClick={() => handleTriggerViolation('overspeed', 'minor', 'Over-Speeding')}
                    disabled={busy}
                    className="rounded-lg border border-slate-300 bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-200"
                  >
                    + Over-Speeding (-5)
                  </button>
                  <button
                    onClick={() => handleTriggerViolation('drowsiness', 'critical', 'Driver Drowsiness')}
                    disabled={busy}
                    className="rounded-lg border border-red-300 bg-red-50 px-3 py-1.5 text-xs font-medium text-red-800 hover:bg-red-100"
                  >
                    + Drowsiness (-25)
                  </button>
                </div>
              </div>
            </div>

            {/* Live Score, Periodic Alcohol Trigger & Finish Journey */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col justify-between space-y-5">
              <div className="space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div>
                    <div className="text-xs text-slate-500">Active Driver</div>
                    <div className="font-semibold text-slate-900">
                      {session.driver.full_name} ({session.driver.driver_code})
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs text-slate-500">Live Safety Score</div>
                    <div className="text-2xl font-bold text-blue-600">{liveScore} / 100</div>
                  </div>
                </div>

                <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="text-xs text-slate-600">
                    Periodic 2-Hour Alcohol Screening Timer
                  </div>
                  <button
                    onClick={() => setPeriodicPromptOpen(true)}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    Trigger 2h Alcohol Check Now
                  </button>
                </div>

                <div>
                  <div className="text-xs font-semibold text-slate-700 mb-2">Session Violation Log</div>
                  {detectedEvents.length === 0 ? (
                    <p className="text-xs text-slate-500">No violations detected during this journey.</p>
                  ) : (
                    <ul className="space-y-1.5 max-h-36 overflow-y-auto">
                      {detectedEvents.map((ev, idx) => (
                        <li
                          key={idx}
                          className="flex items-center justify-between rounded bg-red-50 px-3 py-1.5 text-xs text-red-800"
                        >
                          <span>{ev.time} ? {ev.label}</span>
                          <span className="font-semibold">Score: {ev.score}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>

              <button
                onClick={() => {
                  setClosingIdInput(session.driver.driver_code);
                  setStage('finish_verify');
                }}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-3 text-sm font-semibold text-white hover:bg-slate-800"
              >
                <Flag className="h-4 w-4" /> Finish Journey ? Verify ID & Logout
              </button>
            </div>
          </div>
        </div>
      )}

      {/* STAGE 4: RE-UPLOAD / VERIFY DRIVER ID TO LOGOUT & UNLINK */}
      {stage === 'finish_verify' && session && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
          <div className="flex items-center gap-2.5">
            <LogOut className="h-5 w-5 text-blue-600" />
            <div>
              <h2 className="text-lg font-semibold text-slate-900">
                Step 4: Re-Upload / Verify Driver ID to End Journey & Logout
              </h2>
              <p className="text-sm text-slate-500">
                Opening Driver ID: <span className="font-mono font-semibold">{session.driver.driver_code}</span>. Upload or scan your ID again to verify match, unlink vehicle <span className="font-mono">{session.vehicle.registration_number}</span>, and save trip distance.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
              <label className="flex cursor-pointer flex-col items-center justify-center gap-2 py-4 text-center">
                <Upload className="h-6 w-6 text-blue-600" />
                <span className="text-sm font-medium text-slate-800">
                  {closingFileName ? `Uploaded: ${closingFileName}` : 'Re-Upload Driver ID Card to Verify'}
                </span>
                <input
                  type="file"
                  accept="image/*,.pdf,.txt"
                  className="hidden"
                  onChange={(e) => handleIdFileUpload(e.target.files?.[0], true)}
                />
              </label>
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-sm font-medium text-slate-700">Confirm Driver ID / License</label>
                <input
                  type="text"
                  value={closingIdInput}
                  onChange={(e) => setClosingIdInput(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono uppercase"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-sm font-medium text-slate-700">Destination</label>
                  <input
                    type="text"
                    value={endLocation}
                    onChange={(e) => setEndLocation(e.target.value)}
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700">Trip Distance (km)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={tripKmInput}
                    onChange={(e) => setTripKmInput(e.target.value)}
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>
            </div>
          </div>

          <button
            onClick={handleFinishAndLogout}
            disabled={busy || !closingIdInput.trim()}
            className="w-full rounded-lg bg-emerald-600 px-4 py-3 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            {busy ? 'Verifying ID & Saving Trip?' : 'Verify Matching ID, Unlink Vehicle & Logout'}
          </button>
        </div>
      )}

      {/* COMPLETED SUMMARY */}
      {stage === 'completed_summary' && summary && (
        <div className="rounded-xl border border-emerald-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-emerald-700 font-semibold text-lg">
            <CheckCircle2 className="h-6 w-6" />
            <span>Journey Completed, Vehicle Unlinked & Driver Logged Out</span>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 rounded-lg bg-slate-50 p-4 border border-slate-200">
            <div>
              <div className="text-xs text-slate-500">Driver Verified</div>
              <div className="font-semibold text-slate-900">
                {summary.full_name} ({summary.driver_code})
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Trip / Cumulative Distance</div>
              <div className="font-semibold text-slate-900">
                +{summary.trip_distance_km} km ? {summary.total_km} km total
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Updated Safety Score</div>
              <div className="font-semibold text-blue-600">{summary.final_score} / 100</div>
            </div>
          </div>
          <button
            onClick={resetTerminal}
            className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700"
          >
            Start Next Driver Session
          </button>
        </div>
      )}
    </div>
  );
}
