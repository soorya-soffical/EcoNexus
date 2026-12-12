/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ocean: "#318EBB",
        skyOcean: "#82C5E5",
        deepOcean: "#174B69",
        seafoam: "#A9DCCF",
        softMint: "#DDF1E9",
        warmSand: "#F3EBDD",
        canvas: "#F7FAFC",
        card: "#FFFFFF",
        ink: "#173746",
        mutedInk: "#71848C",
        successGreen: "#239B75",
        warningAmber: "#D69B36",
        errorRed: "#D9534F",
        borderSubtle: "#DCE8ED",
      },
      boxShadow: {
        soft: "0 4px 20px -2px rgba(23, 55, 70, 0.06)",
        pill: "0 8px 30px -4px rgba(23, 75, 105, 0.10)",
      },
    },
  },
  plugins: [],
};
