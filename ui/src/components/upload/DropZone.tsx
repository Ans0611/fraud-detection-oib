import { useDropzone } from "react-dropzone";
import { motion } from "motion/react";
import { Upload } from "lucide-react";

interface DropZoneProps {
  onDrop: (files: File[]) => void;
}

export function DropZone({ onDrop }: DropZoneProps) {
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    maxFiles: 1,
  });

  return (
    <div {...getRootProps()} className="cursor-pointer">
      <input {...getInputProps()} />
      <motion.div
        className={`flex items-center justify-center gap-3 rounded-lg border-2 border-dashed px-4 py-4 text-center transition-colors ${
          isDragActive
            ? "border-cyan-400/60 bg-cyan-400/5"
            : "border-muted-foreground/25 hover:border-violet-400/50 hover:bg-violet-400/5"
        }`}
        animate={{
          scale: isDragActive ? 1.01 : 1,
        }}
        transition={{ duration: 0.2 }}
      >
        <Upload className={`h-5 w-5 shrink-0 ${isDragActive ? "text-cyan-400" : "text-muted-foreground"}`} />
        <p className="text-sm font-medium">
          {isDragActive ? "Drop your PDF here" : "Drag & drop a PDF"}
          <span className="text-xs font-normal text-muted-foreground"> or click to browse</span>
        </p>
      </motion.div>
    </div>
  );
}
