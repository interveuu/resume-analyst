"use client";

export default function Footer() {
  return (
    <footer
      style={{
        borderTop: "1px solid var(--color-border-subtle)",
        padding: "var(--space-xl) 0",
        marginTop: "var(--space-4xl)",
      }}
    >
      <div
        className="container-main"
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          fontSize: "0.8125rem",
          color: "var(--color-text-muted)",
        }}
      >
        <span>
          © {new Date().getFullYear()} Interveuu · AI-Powered CV Analysis
        </span>
        <span style={{ display: "flex", alignItems: "center", gap: 4 }}>
          Built with
          <span style={{ color: "var(--color-accent)" }}>♦</span>
          Next.js + FastAPI
        </span>
      </div>
    </footer>
  );
}
