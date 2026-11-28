import React, { useState, useRef, useEffect } from 'react';
import { Camera, X, RefreshCw, Check, Sliders, RotateCw, Sun, Contrast } from 'lucide-react';
import { Language, translations } from '../utils/translations';

interface DocumentScannerProps {
  lang: Language;
  onCapture: (file: File) => void;
  onClose: () => void;
}

export const DocumentScanner: React.FC<DocumentScannerProps> = ({
  lang,
  onCapture,
  onClose
}) => {
  const t = translations[lang];
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [capturedDataUrl, setCapturedDataUrl] = useState<string | null>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);

  // Image enhancement controls
  const [filterMode, setFilterMode] = useState<'bw' | 'grayscale' | 'color'>('bw');
  const [brightness, setBrightness] = useState<number>(100);
  const [contrast, setContrast] = useState<number>(120);
  const [rotation, setRotation] = useState<number>(0);

  // Initialize camera stream
  useEffect(() => {
    let activeStream: MediaStream | null = null;
    async function startCamera() {
      try {
        const s = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } },
          audio: false
        });
        activeStream = s;
        setStream(s);
        if (videoRef.current) {
          videoRef.current.srcObject = s;
        }
      } catch (err: any) {
        setCameraError(err.message || 'Camera permission denied or camera unavailable.');
      }
    }
    startCamera();

    return () => {
      if (activeStream) {
        activeStream.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  const takePhoto = () => {
    if (!videoRef.current || !canvasRef.current) return;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL('image/jpeg', 0.95);
      setCapturedDataUrl(dataUrl);
    }
  };

  const retakePhoto = () => {
    setCapturedDataUrl(null);
    setRotation(0);
    setBrightness(100);
    setContrast(120);
  };

  const handleApply = () => {
    if (!capturedDataUrl) return;
    // Render with adjustments to final canvas
    const img = new Image();
    img.onload = () => {
      const c = document.createElement('canvas');
      const isRotated = rotation === 90 || rotation === 270;
      c.width = isRotated ? img.height : img.width;
      c.height = isRotated ? img.width : img.height;
      const ctx = c.getContext('2d');
      if (!ctx) return;

      ctx.save();
      ctx.translate(c.width / 2, c.height / 2);
      ctx.rotate((rotation * Math.PI) / 180);

      // Filters
      let filterStr = `brightness(${brightness}%) contrast(${contrast}%)`;
      if (filterMode === 'bw') {
        filterStr += ' grayscale(100%) contrast(160%)';
      } else if (filterMode === 'grayscale') {
        filterStr += ' grayscale(100%)';
      }
      ctx.filter = filterStr;

      ctx.drawImage(img, -img.width / 2, -img.height / 2);
      ctx.restore();

      c.toBlob(
        (blob) => {
          if (blob) {
            const file = new File([blob], `scan_${Date.now()}.jpg`, { type: 'image/jpeg' });
            onCapture(file);
            onClose();
          }
        },
        'image/jpeg',
        0.95
      );
    };
    img.src = capturedDataUrl;
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-3 sm:p-4">
      <div className="bg-white rounded-lg shadow-xl w-full max-w-xl overflow-hidden flex flex-col max-h-[95vh]">
        {/* Header */}
        <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div className="flex items-center gap-2">
            <Camera className="w-5 h-5 text-brand-700" />
            <h3 className="font-semibold text-slate-900 text-sm">{t.scannerTitle}</h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-200 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Viewport */}
        <div className="relative bg-black flex-1 flex items-center justify-center overflow-hidden min-h-[340px] max-h-[460px]">
          {cameraError ? (
            <div className="p-6 text-center text-white max-w-sm">
              <p className="text-red-400 font-semibold mb-2">Camera Unavailable</p>
              <p className="text-xs text-slate-300">{cameraError}</p>
            </div>
          ) : !capturedDataUrl ? (
            <>
              <video
                ref={videoRef}
                autoPlay
                playsInline
                className="w-full h-full object-contain"
              />
              {/* Document Framing Overlay */}
              <div className="absolute inset-8 border-2 border-dashed border-white/60 pointer-events-none rounded-md flex items-center justify-center">
                <span className="bg-black/40 text-white text-[11px] px-2.5 py-1 rounded-full backdrop-blur-sm">
                  Align document within frame
                </span>
              </div>
            </>
          ) : (
            <img
              src={capturedDataUrl}
              alt="Scan capture"
              className="w-full h-full object-contain transition-all"
              style={{
                transform: `rotate(${rotation}deg)`,
                filter: `${filterMode === 'bw' ? 'grayscale(100%) contrast(160%)' : filterMode === 'grayscale' ? 'grayscale(100%)' : ''} brightness(${brightness}%) contrast(${contrast}%)`
              }}
            />
          )}
          <canvas ref={canvasRef} className="hidden" />
        </div>

        {/* Controls */}
        <div className="p-4 bg-white border-t border-slate-200">
          {!capturedDataUrl ? (
            <div className="flex justify-center">
              <button
                type="button"
                onClick={takePhoto}
                disabled={Boolean(cameraError)}
                className="flex items-center gap-2 bg-brand-700 hover:bg-brand-800 disabled:opacity-50 text-white font-semibold px-6 py-2.5 rounded-full shadow-md transition-all active:scale-95 text-sm"
              >
                <Camera className="w-5 h-5" />
                {t.capturePhoto}
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              {/* Filter Mode Selector */}
              <div className="flex items-center justify-between gap-2 border border-slate-200 p-1 rounded-lg bg-slate-50 text-xs font-medium">
                <button
                  type="button"
                  onClick={() => setFilterMode('bw')}
                  className={`flex-1 py-1.5 rounded-md transition-colors ${
                    filterMode === 'bw' ? 'bg-brand-700 text-white font-semibold' : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {t.modeBw}
                </button>
                <button
                  type="button"
                  onClick={() => setFilterMode('grayscale')}
                  className={`flex-1 py-1.5 rounded-md transition-colors ${
                    filterMode === 'grayscale' ? 'bg-brand-700 text-white font-semibold' : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {t.modeGray}
                </button>
                <button
                  type="button"
                  onClick={() => setFilterMode('color')}
                  className={`flex-1 py-1.5 rounded-md transition-colors ${
                    filterMode === 'color' ? 'bg-brand-700 text-white font-semibold' : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {t.modeColor}
                </button>
              </div>

              {/* Sliders for fine-tuning */}
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="flex items-center gap-2">
                  <Sun className="w-4 h-4 text-slate-400" />
                  <input
                    type="range"
                    min="50"
                    max="150"
                    value={brightness}
                    onChange={(e) => setBrightness(Number(e.target.value))}
                    className="w-full accent-brand-700 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
                  />
                  <span className="w-8 text-right text-slate-500">{brightness}%</span>
                </div>
                <div className="flex items-center gap-2">
                  <Contrast className="w-4 h-4 text-slate-400" />
                  <input
                    type="range"
                    min="80"
                    max="200"
                    value={contrast}
                    onChange={(e) => setContrast(Number(e.target.value))}
                    className="w-full accent-brand-700 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
                  />
                  <span className="w-8 text-right text-slate-500">{contrast}%</span>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-100">
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={retakePhoto}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-50"
                  >
                    <RefreshCw className="w-4 h-4" />
                    {t.retake}
                  </button>
                  <button
                    type="button"
                    onClick={() => setRotation((r) => (r + 90) % 360)}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-50"
                  >
                    <RotateCw className="w-4 h-4" />
                    {rotation}°
                  </button>
                </div>
                <button
                  type="button"
                  onClick={handleApply}
                  className="flex items-center gap-1.5 bg-brand-700 hover:bg-brand-800 text-white text-xs font-semibold px-4 py-2 rounded-md shadow-sm"
                >
                  <Check className="w-4 h-4" />
                  {t.applyEnhance}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
