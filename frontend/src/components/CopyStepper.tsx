import React from 'react';
import { Minus, Plus } from 'lucide-react';

interface CopyStepperProps {
  value: number;
  min?: number;
  max?: number;
  onChange: (val: number) => void;
  label?: string;
  helperText?: string;
}

export const CopyStepper: React.FC<CopyStepperProps> = ({
  value,
  min = 1,
  max = 3,
  onChange,
  label = 'Number of Copies',
  helperText = 'Maximum 3 copies per unattended print order',
}) => {
  const handleDecrement = () => {
    if (value > min) onChange(value - 1);
  };

  const handleIncrement = () => {
    if (value < max) onChange(value + 1);
  };

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between">
        <label className="text-sm font-medium text-slate-900">{label}</label>
        <span className="text-xs text-slate-500">{helperText}</span>
      </div>
      <div className="inline-flex items-center w-full sm:w-48 h-11 bg-white border border-slate-200 rounded-lg p-1">
        <button
          type="button"
          onClick={handleDecrement}
          disabled={value <= min}
          aria-label="Decrease copies"
          className="w-10 h-9 flex items-center justify-center rounded-md text-slate-700 hover:bg-slate-100 disabled:opacity-30 disabled:pointer-events-none transition-colors"
        >
          <Minus className="w-4 h-4" />
        </button>

        <div className="flex-1 text-center font-semibold text-slate-900 text-base select-none">
          {value}
        </div>

        <button
          type="button"
          onClick={handleIncrement}
          disabled={value >= max}
          aria-label="Increase copies"
          className="w-10 h-9 flex items-center justify-center rounded-md text-slate-700 hover:bg-slate-100 disabled:opacity-30 disabled:pointer-events-none transition-colors"
        >
          <Plus className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
