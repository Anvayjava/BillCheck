/** @type {import('tailwindcss').Config} */
export default {
  content: ["./src/components/BallotMeasure*.tsx", "./src/components/ui/**/*.tsx", "./src/ballot.css"],
  theme: {
    extend: {
      colors: {
        border: "hsl(var(--ballot-border))",
        background: "hsl(var(--ballot-background))",
        foreground: "hsl(var(--ballot-foreground))",
        card: { DEFAULT: "hsl(var(--ballot-card))", foreground: "hsl(var(--ballot-card-foreground))" },
        primary: { DEFAULT: "hsl(var(--ballot-primary))", foreground: "hsl(var(--ballot-primary-foreground))" },
        secondary: { DEFAULT: "hsl(var(--ballot-secondary))", foreground: "hsl(var(--ballot-secondary-foreground))" },
        muted: { DEFAULT: "hsl(var(--ballot-secondary))", foreground: "hsl(var(--ballot-muted-foreground))" },
        accent: { DEFAULT: "hsl(var(--ballot-accent))", foreground: "hsl(var(--ballot-accent-foreground))" },
        destructive: { DEFAULT: "hsl(var(--ballot-destructive))", foreground: "hsl(var(--ballot-destructive-foreground))" },
        input: "hsl(var(--ballot-input))",
        ring: "hsl(var(--ballot-ring))",
      },
      borderRadius: { lg: "0.75rem", md: "0.5rem", sm: "0.375rem" },
    },
  },
  plugins: [],
};
