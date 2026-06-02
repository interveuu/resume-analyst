import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Underline from "@tiptap/extension-underline";
import {
  Bold,
  Italic,
  UnderlineIcon,
  List,
  ListOrdered,
  Undo2,
  Redo2,
} from "lucide-react";

interface RichTextEditorProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}

export default function RichTextEditor({
  value,
  onChange,
  placeholder = "Enter text...",
}: RichTextEditorProps) {
  const editor = useEditor({
    extensions: [StarterKit, Underline],
    content: value,
    immediatelyRender: false,
    onUpdate: ({ editor }) => {
      onChange(editor.getHTML());
    },
  });

  if (!editor) {
    return null;
  }

  const buttonStyle = {
    padding: "8px 12px",
    fontSize: "0.8125rem",
    borderWidth: "1px",
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    borderRadius: "var(--radius-sm)",
    background: "var(--color-surface)",
    color: "var(--color-text)",
    cursor: "pointer",
    display: "flex",
    alignItems: "center",
    gap: 4,
    transition: "all 0.2s",
  };

  const activeButtonStyle = {
    ...buttonStyle,
    background: "var(--color-accent)",
    color: "white",
    borderColor: "var(--color-accent)",
  };

  return (
    <div>
      <div
        style={{
          display: "flex",
          gap: 4,
          marginBottom: "var(--space-md)",
          padding: "var(--space-sm)",
          background: "var(--color-surface-alt)",
          borderRadius: "var(--radius-md)",
          border: "1px solid var(--color-border-subtle)",
          flexWrap: "wrap",
        }}
      >
        <button
          onClick={() => editor.chain().focus().toggleBold().run()}
          style={editor.isActive("bold") ? activeButtonStyle : buttonStyle}
          title="Bold"
        >
          <Bold size={16} />
        </button>
        <button
          onClick={() => editor.chain().focus().toggleItalic().run()}
          style={editor.isActive("italic") ? activeButtonStyle : buttonStyle}
          title="Italic"
        >
          <Italic size={16} />
        </button>
        <button
          onClick={() => editor.chain().focus().toggleUnderline().run()}
          style={editor.isActive("underline") ? activeButtonStyle : buttonStyle}
          title="Underline"
        >
          <UnderlineIcon size={16} />
        </button>
        <div style={{ width: 1, background: "var(--color-border)" }} />
        <button
          onClick={() => editor.chain().focus().toggleBulletList().run()}
          style={
            editor.isActive("bulletList") ? activeButtonStyle : buttonStyle
          }
          title="Bullet List"
        >
          <List size={16} />
        </button>
        <button
          onClick={() => editor.chain().focus().toggleOrderedList().run()}
          style={
            editor.isActive("orderedList") ? activeButtonStyle : buttonStyle
          }
          title="Ordered List"
        >
          <ListOrdered size={16} />
        </button>
        <div style={{ width: 1, background: "var(--color-border)" }} />
        <button
          onClick={() => editor.chain().focus().undo().run()}
          style={buttonStyle}
          title="Undo"
        >
          <Undo2 size={16} />
        </button>
        <button
          onClick={() => editor.chain().focus().redo().run()}
          style={buttonStyle}
          title="Redo"
        >
          <Redo2 size={16} />
        </button>
      </div>

      <EditorContent
        editor={editor}
        className="rich-text-editor"
        style={{
          minHeight: 200,
          padding: "var(--space-md)",
          border: "1px solid var(--color-border)",
          borderRadius: "var(--radius-md)",
          background: "var(--color-surface)",
          color: "var(--color-text)",
          lineHeight: 1.6,
          fontFamily: "'Inter', sans-serif",
          fontSize: "1rem",
          outline: "none",
        }}
      />
    </div>
  );
}
