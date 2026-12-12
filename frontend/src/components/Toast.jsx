import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, AlertCircle } from "lucide-react";

// Small notification in the bottom-right corner. It slides in and fades out.
export default function Toast({ message }) {
  const isError = message?.type === "error";

  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 max-w-sm">
      <AnimatePresence mode="wait">
        {message && (
          <motion.div
            key={message.id}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            transition={{ duration: 0.2 }}
            className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm shadow-xl ${
              isError
                ? "border-bad/30 bg-surface text-bad"
                : "border-ok/30 bg-surface text-ok"
            }`}
          >
            {isError ? <AlertCircle size={16} className="mt-0.5 shrink-0" /> : <CheckCircle2 size={16} className="mt-0.5 shrink-0" />}
            <span className="text-ink">{message.text}</span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}