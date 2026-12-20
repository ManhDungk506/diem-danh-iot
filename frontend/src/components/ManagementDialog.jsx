import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';

export default function ManagementDialog({ title, onClose, children }) {
  const dialog = useRef(null);
  useEffect(() => {
    const node = dialog.current;
    node.showModal();
    return () => node.close();
  }, []);

  return (
    <dialog ref={dialog} onCancel={event => { event.preventDefault(); onClose(); }} aria-label={title}
      className="m-auto w-[min(34rem,94vw)] rounded-2xl p-6 text-slate-800 shadow-xl backdrop:bg-slate-900/55">
      <div className="flex justify-between items-center mb-5 gap-3">
        <h3 className="text-lg font-bold">{title}</h3>
        <button onClick={onClose} aria-label="Đóng" className="btn p-2"><X size={17}/></button>
      </div>
      {children}
    </dialog>
  );
}
