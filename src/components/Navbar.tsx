"use client";

import { motion } from "framer-motion";
import Link from "next/link";

export default function Navbar() {
  return (
    <motion.nav
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: [0.25, 0.46, 0.45, 0.94] }}
      style={{
        position: "sticky",
        top: 0,
        zIndex: 50,
        borderBottom: "1px solid var(--color-border-subtle)",
        backgroundColor: "var(--color-surface)",
      }}
    >
      <div
        className="container-main"
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          height: "64px",
        }}
      >
        {/* Logo */}
        <Link
          href="/"
          style={{
            display: "flex",
            alignItems: "center",
            gap: "10px",
            textDecoration: "none",
          }}
        >
          <img
            src="/logo.png"
            alt="Interveuu Logo"
            style={{
              width: 275,
              height: 32,
              borderRadius: "var(--radius-sm)",
              objectFit: "contain",
            }}
          />
        </Link>

        {/* Nav links */}
        <div style={{ display: "flex", alignItems: "center", gap: "var(--space-xl)" }}>
          <Link
            href="/"
            style={{
              color: "var(--color-text-secondary)",
              textDecoration: "none",
              fontSize: "0.875rem",
              fontWeight: 500,
              transition: "color var(--duration-fast) var(--ease-out)",
            }}
            onMouseEnter={(e) =>
              (e.currentTarget.style.color = "var(--color-text)")
            }
            onMouseLeave={(e) =>
              (e.currentTarget.style.color = "var(--color-text-secondary)")
            }
          >
            Home
          </Link>
          <Link
            href="/history"
            style={{
              color: "var(--color-text-secondary)",
              textDecoration: "none",
              fontSize: "0.875rem",
              fontWeight: 500,
              transition: "color var(--duration-fast) var(--ease-out)",
            }}
            onMouseEnter={(e) =>
              (e.currentTarget.style.color = "var(--color-text)")
            }
            onMouseLeave={(e) =>
              (e.currentTarget.style.color = "var(--color-text-secondary)")
            }
          >
            History
          </Link>
          <Link href="/analyze" className="btn-primary" style={{ padding: "8px 20px", fontSize: "0.8125rem" }}>
            New Analysis
          </Link>
        </div>
      </div>
    </motion.nav>
  );
}
