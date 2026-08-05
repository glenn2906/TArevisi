import React from 'react';

export default function Card({ children, className = '', padding = 'md', ...props }) {
  const paddings = {
    none: '',
    sm: 'p-2',
    md: 'p-4',
    lg: 'p-6',
  };

  return (
    <div 
      className={`bg-surface-container-lowest rounded-xl shadow-level-1 ${paddings[padding]} ${className}`} 
      {...props}
    >
      {children}
    </div>
  );
}
