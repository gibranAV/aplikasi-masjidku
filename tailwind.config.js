/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./static/js/**/*.js",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "sans-serif"],
        arabic: ['"Amiri"', "serif"],
      },
      colors: {
        emerald: {
          850: "#064E3B",
          900: "#043927",
          950: "#042F24",
        },
        champagne: {
          100: "#FBF7EB",
          200: "#F3E7C4",
          300: "#E5CE8C",
          400: "#D4AF37",
          500: "#C5A059",
          600: "#A3803C",
        },
        ivory: "#F8FAF9",
        bento: "#FBFAF6",
        sage: {
          50: "#F4F8F4",
          100: "#EDF3ED",
          200: "#DCE8DE",
          300: "#C7D8CB",
        },
        cream: {
          100: "#FBF1D9",
          200: "#F5E6BF",
        },
        deep: "#0B3B2E",
      },
      animation: {
        "slide-up": "slideUp 0.26s cubic-bezier(0.16, 1, 0.3, 1) forwards",
      },
      keyframes: {
        slideUp: {
          "0%": { transform: "translateY(18px)", opacity: "0" },
          "100%": { transform: "translateY(0)", opacity: "1" },
        },
      },
    },
  },
  plugins: [],
}
