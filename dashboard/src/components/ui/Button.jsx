import React from 'react';

export default function Button({ children, variant = 'primary', className = '', ...props }) {
  const baseStyles = 'inline-flex items-center justify-center px-4 py-2 rounded-md text-label-md font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-primary focus:ring-offset-2';
  
  const variants = {
    primary: 'bg-primary-container text-on-primary hover:bg-primary-container/90 active:bg-primary-container/80',
    secondary: 'border border-outline text-secondary hover:bg-surface-container active:bg-surface-container-high',
    outline: 'border border-primary-container text-primary-container hover:bg-primary-container/10 active:bg-primary-container/20',
  };

  return (
    <button className={`${baseStyles} ${variants[variant]} ${className}`} {...props}>
      {children}
    </button>
  );
}
