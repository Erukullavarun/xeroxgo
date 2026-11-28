import React, { useRef, useState } from 'react';
import { Upload, FileUp, Camera, AlertCircle } from 'lucide-react';

interface UploadZoneProps {
  onFilesSelected: (files: FileList | null) => void;
  isUploading: boolean;
  uploadProgress?: number;
  onOpenScanner?: () => void;
  acceptedFileTypes?: string;
  maxSizeMB?: number;
}

export const UploadZone: React.FC<UploadZoneProps> = ({
  onFilesSelected,
  isUploading,
  uploadProgress,
  onOpenScanner,
  acceptedFileTypes = '.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.jpg,.jpeg,.png,.webp,.txt',
  maxSizeMB = 25,
}) => {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isDragOver, setIsDragOver] = useState(false);

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(true);
  };

  const handleDragLeave = () => {
    setIsDragOver(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      onFilesSelected(e.dataTransfer.files);
    }
  };

  const handleClick = () => {
    fileInputRef.current?.click();
  };

  return (
    <div
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      className={`relative border-2 border-dashed rounded-xl p-6 sm:p-8 text-center transition-colors bg-white ${
        isDragOver
          ? 'border-blue-600 bg-blue-50/50'
          : 'border-slate-200 hover:border-slate-300'
      }`}
    >
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept={acceptedFileTypes}
        onChange={(e) => onFilesSelected(e.target.files)}
        className="hidden"
        id="xeroxgo-file-input"
      />

      <div className="flex flex-col items-center justify-center max-w-sm mx-auto">
        <div className="w-12 h-12 rounded-xl bg-slate-100 flex items-center justify-center text-slate-600 mb-3.5">
          <Upload className="w-6 h-6 text-blue-700" />
        </div>

        <h3 className="text-base font-semibold text-slate-900 mb-1">
          Upload Files to Print
        </h3>
        <p className="text-xs text-slate-500 mb-4 leading-relaxed">
          PDF, Word, Excel, PowerPoint, JPG, PNG, WEBP, or TXT
          <span className="block text-[11px] text-slate-400 mt-0.5">Maximum {maxSizeMB}MB per file</span>
        </p>

        <div className="flex flex-wrap items-center justify-center gap-2.5 w-full">
          <button
            type="button"
            onClick={handleClick}
            disabled={isUploading}
            className="inline-flex items-center justify-center gap-2 h-11 px-5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white font-medium text-sm transition-colors shadow-sm disabled:opacity-50 disabled:pointer-events-none"
          >
            <FileUp className="w-4 h-4" />
            <span>Choose Files</span>
          </button>

          {onOpenScanner && (
            <button
              type="button"
              onClick={onOpenScanner}
              disabled={isUploading}
              className="inline-flex items-center justify-center gap-2 h-11 px-4 rounded-lg bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 font-medium text-sm transition-colors"
            >
              <Camera className="w-4 h-4 text-slate-500" />
              <span>Camera</span>
            </button>
          )}
        </div>

        {isUploading && (
          <div className="w-full mt-4 flex flex-col gap-1.5">
            <div className="flex items-center justify-between text-xs text-slate-600 font-medium">
              <span>Uploading & converting document...</span>
              <span>{uploadProgress !== undefined ? `${uploadProgress}%` : ''}</span>
            </div>
            <div className="w-full h-1.5 bg-slate-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-blue-700 transition-all duration-300"
                style={{ width: `${uploadProgress || 60}%` }}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
