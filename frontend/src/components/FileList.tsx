import React, { useRef } from 'react';
import {
  FileText, Image as ImageIcon, Trash2, Edit3, ArrowUp,
  ArrowDown, RefreshCw, Scissors, Eye
} from 'lucide-react';
import { UploadedFileItem } from '../types';

interface FileListProps {
  files: UploadedFileItem[];
  onRemoveFile: (id: string) => void;
  onEditImage?: (id: string) => void;
  onEditDoc?: (id: string) => void;
  onMoveUp?: (index: number) => void;
  onMoveDown?: (index: number) => void;
  onReplaceFile?: (id: string, newFile: File) => void;
}

export const FileList: React.FC<FileListProps> = ({
  files,
  onRemoveFile,
  onEditImage,
  onEditDoc,
  onMoveUp,
  onMoveDown,
  onReplaceFile,
}) => {
  const replaceInputRefs = useRef<Record<string, HTMLInputElement | null>>({});

  if (files.length === 0) return null;

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const handleFileChange = (fileId: string, e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0] && onReplaceFile) {
      onReplaceFile(fileId, e.target.files[0]);
    }
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between text-xs font-semibold text-slate-600 px-1">
        <span>Files in Print Order ({files.length})</span>
        <span className="font-bold text-slate-800">
          Total: {files.reduce((acc, f) => acc + (f.page_count || 1), 0)} pages
        </span>
      </div>

      <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl bg-white overflow-hidden shadow-xs">
        {files.map((file, idx) => {
          const isImage = ['jpg', 'jpeg', 'png', 'webp', 'heic'].includes(file.file_type);

          return (
            <div
              key={file.id}
              className="flex items-center justify-between p-3 sm:p-3.5 hover:bg-slate-50/50 transition-colors gap-3"
            >
              {/* Hidden file input for replacement */}
              <input
                type="file"
                ref={(el) => (replaceInputRefs.current[file.id] = el)}
                onChange={(e) => handleFileChange(file.id, e)}
                className="hidden"
              />

              {/* Left: Reorder Stepper + Thumbnail + Info */}
              <div className="flex items-center gap-3 min-w-0">
                {/* Move Up / Down Buttons */}
                <div className="flex flex-col gap-0.5 flex-shrink-0">
                  <button
                    type="button"
                    onClick={() => onMoveUp && onMoveUp(idx)}
                    disabled={idx === 0 || !onMoveUp}
                    className="p-1 rounded text-slate-400 hover:text-slate-800 hover:bg-slate-100 disabled:opacity-20 disabled:pointer-events-none"
                    title="Move earlier in queue"
                  >
                    <ArrowUp className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => onMoveDown && onMoveDown(idx)}
                    disabled={idx === files.length - 1 || !onMoveDown}
                    className="p-1 rounded text-slate-400 hover:text-slate-800 hover:bg-slate-100 disabled:opacity-20 disabled:pointer-events-none"
                    title="Move later in queue"
                  >
                    <ArrowDown className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div className="w-11 h-11 rounded-lg bg-slate-100 border border-slate-200 flex-shrink-0 overflow-hidden flex items-center justify-center shadow-xs">
                  {file.thumbnail_url ? (
                    <img
                      src={file.thumbnail_url}
                      alt={file.original_filename}
                      className="w-full h-full object-cover"
                    />
                  ) : isImage ? (
                    <ImageIcon className="w-5 h-5 text-slate-500" />
                  ) : (
                    <FileText className="w-5 h-5 text-blue-700" />
                  )}
                </div>

                <div className="min-w-0 flex flex-col">
                  <span className="text-sm font-semibold text-slate-900 truncate">
                    {file.original_filename}
                  </span>
                  <div className="flex items-center gap-2 text-xs text-slate-500">
                    <span>{formatFileSize(file.file_size_bytes)}</span>
                    <span>•</span>
                    <span className="font-semibold text-slate-700">
                      {file.page_count} {file.page_count === 1 ? 'page' : 'pages'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Right: Actions */}
              <div className="flex items-center gap-1 flex-shrink-0">
                {/* Edit Button (Doc editor for PDF, Image editor for images) */}
                {isImage && onEditImage && (
                  <button
                    type="button"
                    onClick={() => onEditImage(file.id)}
                    className="p-2 rounded-lg text-slate-600 hover:text-blue-700 hover:bg-blue-50 transition-colors"
                    title="Edit Photo Sizing & Enhancements"
                  >
                    <Edit3 className="w-4 h-4" />
                  </button>
                )}

                {!isImage && onEditDoc && (
                  <button
                    type="button"
                    onClick={() => onEditDoc(file.id)}
                    className="p-2 rounded-lg text-slate-600 hover:text-blue-700 hover:bg-blue-50 transition-colors"
                    title="Document Page Editor (Delete, Rotate, Reorder)"
                  >
                    <Edit3 className="w-4 h-4" />
                  </button>
                )}

                {/* Replace File Button */}
                {onReplaceFile && (
                  <button
                    type="button"
                    onClick={() => replaceInputRefs.current[file.id]?.click()}
                    className="p-2 rounded-lg text-slate-400 hover:text-slate-800 hover:bg-slate-100 transition-colors"
                    title="Replace with different file"
                  >
                    <RefreshCw className="w-4 h-4" />
                  </button>
                )}

                {/* Remove File Button */}
                <button
                  type="button"
                  onClick={() => onRemoveFile(file.id)}
                  className="p-2 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                  title="Remove File"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
