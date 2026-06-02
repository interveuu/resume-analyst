interface FormattedTextProps {
  content: string;
}

export default function FormattedText({ content }: FormattedTextProps) {
  return (
    <div
      className="formatted-content"
      dangerouslySetInnerHTML={{ __html: content }}
      style={{
        fontSize: "0.95rem",
        lineHeight: 1.7,
        color: "var(--color-text)",
      }}
    />
  );
}
