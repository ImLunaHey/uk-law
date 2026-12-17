import type { ReactNode } from "react";
const repeat = (count: number, draw: (index: number) => ReactNode) =>
  Array.from({ length: count }, (_, i) => draw(i));

function Tower({ x, y, width = 18 }: { x: number; y: number; width?: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d={`M0 140V0h${width}v140 M-1 4h${width + 2}M-1 9h${width + 2}`} />
      {[0, width].map((n) => (
        <path key={n} transform={`translate(${n} 0)`} d="M-1 140V-6L0-16 1-6V140M-2-4h4M-2-1h4" />
      ))}
      {repeat(5, (i) => (
        <g key={i} transform={`translate(0 ${14 + i * 15})`}>
          {repeat(3, (j) => (
            <path
              key={j}
              transform={`translate(${3 + (j * (width - 8)) / 2} 0)`}
              d="M0 9V2L1 0l1 2v7z"
            />
          ))}
          <path d={`M0 11h${width}`} />
        </g>
      ))}
    </g>
  );
}

export default function Parliament() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 400 160"
      className="palace hidden md:block"
      fill="none"
      stroke="currentColor"
      strokeWidth=".85"
      strokeLinejoin="round"
    >
      <defs>
        <clipPath id="skyline">
          <rect width="400" height="143" />
        </clipPath>
        <pattern id="hatch" width="3" height="3" patternUnits="userSpaceOnUse">
          <path d="M0 3 3 0" strokeWidth=".55" />
        </pattern>
      </defs>
      <g clipPath="url(#skyline)">
        <path
          strokeWidth=".65"
          d="M8 113h42m-23-6h40M64 51h58m-42-5h24m91 16h73m-52-6h33m69 21h60m-35-5h21M142 78h29"
        />
        <path d="M19 143v-15h13v-5h12v-9h19v-7h16M332 142v-33h8v-8h6v8h6v8h15v5h8v7h12v14" />
        <Tower x={71} y={70} width={25} />
        <path d="M84 70V32m0 3 14 3-14 3M70 76h28M74 69v-6l2-3 2 3v6m11 0v-6l2-3 2 3v6" />
        <path
          fill="url(#hatch)"
          d="M99 101l9-15h52l7 15M189 101l10-15h54l9 15M260 101l9-16h28l6 16"
        />
        <path d="M167 99V77l5-7 5-28 5 28 5 7v22M165 77h24m-23 4h22m-17-11h12M177 42v-9m-3 51v16m6-16v16" />
        {repeat(12, (i) => (
          <g key={i} transform={`translate(${98 + i * 17} 101)`}>
            <path d="M0 42V0h17v42M0 4h17M0 20h17M0 23h17M0 36h17M1 0v-5L2-9l1 4v5" />
            {repeat(3, (j) => (
              <path
                key={j}
                transform={`translate(${3 + j * 5} 0)`}
                d="M0 17V9l1-2 1 2v8zM0 34v-7l1-2 1 2v7z"
              />
            ))}
          </g>
        ))}
        {[115, 183, 251].map((x) => (
          <g key={x} transform={`translate(${x} 0)`} fill="#fff">
            <path d="M-6 144V86l2-8 1 7 3-11 3 11 1-7 2 8v58" />
            <path d="M-6 88H6M-6 93H6M-6 114H6M-6 117H6M-3 98v13m3-13v13m3-13v13M-3 121v17m3-17v17m3-17v17" />
          </g>
        ))}
        <g transform="translate(302 0)">
          <path d="M0 143V53h30v90M-2 53h34l-4-6H2zM3 47V37h24v10M0 37h30l-8-13H8zM9 24l3-5 3-14 3 14 3 5M15 5V0M-1 54V43l2 4m30 7V43l-2 4M4 37v-6m22 6v-6M-2 80h34v3H-2zM0 87h30M0 125h30M0 129h30" />
          <path fill="url(#hatch)" d="M0 37h30l-8-13H8zM-2 53h34l-4-6H2zM25 86h5v57h-5z" />
          {repeat(6, (i) => (
            <path
              key={i}
              d={`M${5 + i * 4} 39v7M${4 + i * 4} 122V92l1-3 1 3v30zM${5 + i * 4} 132v10`}
            />
          ))}
          <circle cx="15" cy="67" r="11.5" />
          <circle cx="15" cy="67" r="9" />
          {repeat(12, (i) => (
            <path key={i} transform={`rotate(${i * 30} 15 67)`} d="M15 56v2" />
          ))}
          <path strokeWidth="1.4" d="m10 63 5 4 5-6" />
        </g>
      </g>
      <path d="M5 143h390m-366 3h105m60 0h167m-308 4h42m33 1h110m23 0h64m-44 4h26" />
    </svg>
  );
}
