import React from 'react';
import { FileText, Image as ImageIcon, Trash2, Edit3, AlertCircle } from 'lucide-react';
import { UploadedFileItem } from '../types';

interface FileListProps {
  files: UploadedFileItem[];
  onRemoveFile: (id: string) => void;
  onEditImage?: (id: string) => void;
  onReplaceFile?: (id: string) => void;
}

export const FileList: React.FC<FileListProps> = ({
  files,
  onRemoveFile,
  onEditImage,
}) => {
  if (files.length === 0) return null;

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between text-xs font-medium text-slate-500 px-1">
        <span>Selected Documents ({files.length})</span>
        <span>
          Total: {files.reduce((acc, f) => acc + (f.page_count || 1), 0)} pages
        </span>
      </div>

      <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl bg-white overflow-hidden">
        {files.map((file) => {
          const isImage = ['jpg', 'jpeg', 'png', 'webp', 'heic'].includes(file.file_type);

          return (
            <div
              key={file.id}
              className="flex items-center justify-between p-3 sm:p-3.5 hover:bg-slate-50/50 transition-colors gap-3"
            >
              {/* Left: Thumbnail & Name */}
              <div className="flex items-center gap-3 min-w-0">
                <div className="w-10 h-10 rounded-lg bg-slate-100 border border-slate-200 flex-shrink-0 overflow-hidden flex items-center justify-center">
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
                  <span className="text-sm font-medium text-slate-900 truncate">
                    {file.original_filename}
                  </span>
                  <div className="flex items-center gap-2 text-xs text-slate-500">
                    <span>{formatFileSize(file.file_size_bytes)}</span>
                    <span>•</span>
                    <span className="font-medium text-slate-700">
                      {file.page_count} {file.page_count === 1 ? 'page' : 'pages'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Right: Actions */}
              <div className="flex items-center gap-1.5 flex-shrink-0">
                {isImage && onEditImage && (
                  <button
                    type="button"
                    onClick={() => onEditImage(file.id)}
                    className="p-2 rounded-lg text-slate-500 hover:text-slate-800 hover:bg-slate-100 transition-colors"
                    title="Edit Photo Sizing"
                  >
                    <Edit3 className="w-4 h-4" />
                  </button>
                )}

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
