"use client";

import { useCallback, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Upload, FileText, X, ChevronDown, ChevronUp, Trash2, AlertTriangle } from "lucide-react";

interface FileUploadProps {
  files: File[];
  onChange: (files: File[]) => void;
}

export default function FileUpload({ files, onChange }: FileUploadProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [showAllFiles, setShowAllFiles] = useState(false);

  const VISIBLE_LIMIT = 5;

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setIsDragging(false);
      const dropped = Array.from(e.dataTransfer.files).filter(
        (f) =>
          f.name.toLowerCase().endsWith(".pdf") ||
          f.name.toLowerCase().endsWith(".docx")
      );
      onChange([...files, ...dropped]);
    },
    [files, onChange]
  );

  const handleFileInput = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      if (e.target.files) {
        const selected = Array.from(e.target.files);
        onChange([...files, ...selected]);
      }
    },
    [files, onChange]
  );

  const removeFile = useCallback(
    (index: number) => {
      onChange(files.filter((_, i) => i !== index));
    },
    [files, onChange]
  );

  const clearAll = useCallback(() => {
    onChange([]);
    setShowAllFiles(false);
  }, [onChange]);

  // Calculate stats
  const totalSize = files.reduce((acc, f) => acc + f.size, 0);
  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  // Detect duplicates
  const nameCounts = files.reduce<Record<string, number>>((acc, f) => {
    acc[f.name] = (acc[f.name] || 0) + 1;
    return acc;
  }, {});
  const duplicates = Object.entries(nameCounts)
    .filter(([, count]) => count > 1)
    .map(([name]) => name);

  const visibleFiles = showAllFiles ? files : files.slice(0, VISIBLE_LIMIT);
  const hiddenCount = files.length - VISIBLE_LIMIT;

  return (
    <div>
      {/* Drop zone */}
      <div
        className={`drop-zone ${isDragging ? "active" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        onClick={() => document.getElementById("cv-file-input")?.click()}
      >
        <input
          id="cv-file-input"
          type="file"
          multiple
          accept=".pdf,.docx"
          style={{ display: "none" }}
          onChange={handleFileInput}
        />
        <motion.div
          animate={{ y: isDragging ? -4 : 0 }}
          transition={{ duration: 0.2 }}
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: "var(--space-md)",
          }}
        >
          <div
            style={{
              width: 48,
              height: 48,
              borderRadius: "var(--radius-lg)",
              background: "var(--color-accent-soft)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <Upload size={22} color="var(--color-accent)" />
          </div>
          <div>
            <p
              style={{
                fontWeight: 500,
                color: "var(--color-text)",
                marginBottom: 4,
              }}
            >
              Drop CV files here, or{" "}
              <span style={{ color: "var(--color-accent)", textDecoration: "underline" }}>
                browse
              </span>
            </p>
            <p
              style={{
                fontSize: "0.8125rem",
                color: "var(--color-text-muted)",
              }}
            >
              PDF and DOCX files accepted · Supports 100+ files
            </p>
          </div>
        </motion.div>
      </div>

      {/* File summary bar */}
      <AnimatePresence>
        {files.length > 0 && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                marginTop: "var(--space-md)",
                padding: "10px 14px",
                borderRadius: "var(--radius-md)",
                background: "var(--color-accent-soft)",
                border: "1px solid var(--color-accent)",
              }}
            >
              <span style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--color-accent)" }}>
                {files.length} file{files.length !== 1 ? "s" : ""} · {formatSize(totalSize)}
              </span>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  clearAll();
                }}
                style={{
                  background: "none",
                  border: "none",
                  cursor: "pointer",
                  padding: "4px 10px",
                  borderRadius: "var(--radius-sm)",
                  display: "flex",
                  alignItems: "center",
                  gap: 4,
                  fontSize: "0.8125rem",
                  color: "var(--color-no)",
                  fontWeight: 500,
                  transition: "opacity var(--duration-fast)",
                }}
                onMouseEnter={(e) => (e.currentTarget.style.opacity = "0.7")}
                onMouseLeave={(e) => (e.currentTarget.style.opacity = "1")}
              >
                <Trash2 size={14} />
                Clear All
              </button>
            </div>

            {/* Duplicate warning */}
            {duplicates.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 8,
                  marginTop: "var(--space-sm)",
                  padding: "8px 14px",
                  borderRadius: "var(--radius-md)",
                  background: "rgba(234, 179, 8, 0.1)",
                  border: "1px solid rgba(234, 179, 8, 0.3)",
                  fontSize: "0.8125rem",
                  color: "rgb(202, 138, 4)",
                }}
              >
                <AlertTriangle size={14} />
                Duplicate files detected: {duplicates.join(", ")}
              </motion.div>
            )}

            {/* File list */}
            <div
              style={{
                marginTop: "var(--space-sm)",
                display: "flex",
                flexDirection: "column",
                gap: "var(--space-sm)",
              }}
            >
              {visibleFiles.map((file, i) => (
                <motion.div
                  key={`${file.name}-${i}`}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: 10 }}
                  transition={{ delay: i * 0.02 }}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    padding: "10px 14px",
                    borderRadius: "var(--radius-md)",
                    background: duplicates.includes(file.name)
                      ? "rgba(234, 179, 8, 0.05)"
                      : "var(--color-surface-alt)",
                    border: duplicates.includes(file.name)
                      ? "1px solid rgba(234, 179, 8, 0.2)"
                      : "1px solid var(--color-border-subtle)",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "var(--space-sm)",
                    }}
                  >
                    <FileText size={16} color="var(--color-accent)" />
                    <span style={{ fontSize: "0.875rem", fontWeight: 500 }}>
                      {file.name}
                    </span>
                    <span
                      style={{
                        fontSize: "0.75rem",
                        color: "var(--color-text-muted)",
                      }}
                    >
                      {formatSize(file.size)}
                    </span>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      removeFile(i);
                    }}
                    style={{
                      background: "none",
                      border: "none",
                      cursor: "pointer",
                      padding: 4,
                      borderRadius: "var(--radius-sm)",
                      display: "flex",
                      color: "var(--color-text-muted)",
                      transition: "color var(--duration-fast)",
                    }}
                    onMouseEnter={(e) =>
                      (e.currentTarget.style.color = "var(--color-no)")
                    }
                    onMouseLeave={(e) =>
                      (e.currentTarget.style.color = "var(--color-text-muted)")
                    }
                  >
                    <X size={16} />
                  </button>
                </motion.div>
              ))}

              {/* Show more / less toggle */}
              {hiddenCount > 0 && (
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    setShowAllFiles(!showAllFiles);
                  }}
                  style={{
                    background: "none",
                    border: "1px dashed var(--color-border)",
                    cursor: "pointer",
                    padding: "10px 14px",
                    borderRadius: "var(--radius-md)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    gap: 6,
                    fontSize: "0.8125rem",
                    color: "var(--color-text-secondary)",
                    fontWeight: 500,
                    transition: "all var(--duration-fast)",
                  }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.borderColor = "var(--color-accent)";
                    e.currentTarget.style.color = "var(--color-accent)";
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.borderColor = "var(--color-border)";
                    e.currentTarget.style.color = "var(--color-text-secondary)";
                  }}
                >
                  {showAllFiles ? (
                    <>
                      <ChevronUp size={14} />
                      Show less
                    </>
                  ) : (
                    <>
                      <ChevronDown size={14} />
                      Show {hiddenCount} more file{hiddenCount !== 1 ? "s" : ""}
                    </>
                  )}
                </button>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
