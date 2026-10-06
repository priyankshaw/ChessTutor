import React from 'react';

export default function KingLogo({ className = "w-6 h-6", color = "#161512" }) {
  return (
    <svg 
      viewBox="0 0 48 48" 
      fill="none" 
      xmlns="http://www.w3.org/2000/svg"
      className={className}
    >
      {/* King Crown Cross Top */}
      <path 
        d="M24 5V13M20 9H28" 
        stroke={color} 
        strokeWidth="2.75" 
        strokeLinecap="round" 
        strokeLinejoin="round" 
      />

      {/* Cross Finial Core */}
      <circle cx="24" cy="9" r="1.5" fill={color} />

      {/* Main King Crown Crest */}
      <path 
        d="M14 20C14 17.5 17 15 24 15C31 15 34 17.5 34 20C34 24 30 25.5 30 28H18C18 25.5 14 24 14 20Z" 
        fill={color} 
        stroke={color} 
        strokeWidth="1.5" 
        strokeLinejoin="round"
      />

      {/* Crown Jewels / Points */}
      <path 
        d="M12 21L14.5 25.5H33.5L36 21L30 23.5L24 18L18 23.5L12 21Z" 
        fill="rgba(255, 255, 255, 0.25)" 
      />

      {/* Royal Collar / Band */}
      <rect 
        x="17" 
        y="28.5" 
        width="14" 
        height="3" 
        rx="1" 
        fill={color} 
      />

      {/* King Body / Robe */}
      <path 
        d="M16 32.5C13 36 10 39.5 10 42H38C38 39.5 35 36 32 32.5H16Z" 
        fill={color} 
        stroke={color} 
        strokeWidth="1.5" 
        strokeLinejoin="round"
      />

      {/* Ermine Trim Accent Lines */}
      <path 
        d="M15 38.5C20 40 28 40 33 38.5" 
        stroke="rgba(255, 255, 255, 0.3)" 
        strokeWidth="1.5" 
        strokeLinecap="round" 
      />

      {/* Solid Base Pedestal */}
      <rect 
        x="8" 
        y="42" 
        width="32" 
        height="3.5" 
        rx="1.75" 
        fill={color} 
      />
    </svg>
  );
}
