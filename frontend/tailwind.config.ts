import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#07101F",
          900: "#0B1628",
          800: "#11223D",
          700: "#193155",
          600: "#244471",
        },
        brand: {
          50: "#EFF6FF",
          100: "#DBEAFE",
          200: "#BFDBFE",
          500: "#3B82F6",
          600: "#2563EB",
          700: "#1D4ED8",
        },
        surface: {
          DEFAULT: "#F4F7FB",
          muted: "#EDF2F7",
          border: "#E2E8F0",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "-apple-system", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px 0 rgba(11, 22, 40, 0.04), 0 1px 3px 0 rgba(11, 22, 40, 0.03)",
        elevated: "0 10px 25px -5px rgba(11, 22, 40, 0.08), 0 4px 10px -2px rgba(11, 22, 40, 0.04)",
      },
    },
  },
  plugins: [],
};
export default config;
