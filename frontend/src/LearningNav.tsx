import React, { createContext, useContext } from "react";
import { createPortal } from "react-dom";

export const LearningNavigation = createContext<HTMLElement | null>(null);

export function CourseBackLinks({ onClose }: { onClose: () => void; label?: string }) {
  const slot = useContext(LearningNavigation);
  const button = <button onClick={onClose}>← Back to course</button>;
  return slot ? createPortal(button, slot) : button;
}
