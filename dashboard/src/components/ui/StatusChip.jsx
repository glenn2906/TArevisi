import React from 'react';

export default function StatusChip({ status, label, className = '' }) {
  const styles = {
    success: 'bg-emerald-100 text-emerald-800',
    warning: 'bg-amber-100 text-amber-800',
    error: 'bg-error-container text-on-error-container',
    info: 'bg-primary-fixed text-on-primary-fixed',
    default: 'bg-surface-variant text-on-surface-variant',
  };

  const selectedStyle = styles[status] || styles.default;

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-label-sm font-semibold ${selectedStyle} ${className}`}>
      {label}
    </span>
  );
}
