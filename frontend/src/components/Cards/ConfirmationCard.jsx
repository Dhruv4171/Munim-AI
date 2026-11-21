import React, { useState } from 'react';
import { formatRupees, formatDate } from '../../utils/format';
import { CheckCircle2, XCircle, AlertTriangle, ArrowRight } from 'lucide-react';

export default function ConfirmationCard({ data, onAction }) {
  const [submitting, setSubmitting] = useState(false);
  const [resolved, setResolved] = useState(null);

  const { pending_action_id, action, preview, warning } = data;

  const handleConfirm = async () => {
    setSubmitting(true);
    try {
      await onAction('confirm', { pending_action_id });
      setResolved('confirmed');
    } catch (err) {
      console.error(err);
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async () => {
    setSubmitting(true);
    try {
      await onAction('reject', { pending_action_id });
      setResolved('cancelled');
    } catch (err) {
      console.error(err);
    } finally {
      setSubmitting(false);
    }
  };

  if (resolved === 'confirmed') {
    return (
      <div className="glass-card p-4 border-emerald-500/30 flex items-center gap-3 text-emerald-400">
        <CheckCircle2 size={18} />
        <span className="text-sm font-medium">Confirmed and saved to your records.</span>
      </div>
    );
  }

  if (resolved === 'cancelled') {
    return (
      <div className="glass-card p-4 border-rose-500/30 flex items-center gap-3 text-rose-400">
        <XCircle size={18} />
        <span className="text-sm font-medium">Draft discarded. Nothing was changed.</span>
      </div>
    );
  }

  return (
    <div className="glass-card p-4 animate-fade-in space-y-3 border-cyan-500/30">
      <div className="flex items-center justify-between pb-2 border-b border-white/10">
        <span className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
          Proposal • {action.replace('_', ' ')}
        </span>
        <span className="text-xs text-slate-400">Tap to confirm</span>
      </div>

      {warning && (
        <div className="flex items-start gap-2 p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/20 text-amber-300 text-xs">
          <AlertTriangle size={16} className="shrink-0 mt-0.5" />
          <span>{warning}</span>
        </div>
      )}

      <div className="space-y-1.5 text-sm">
        {preview.amount_minor != null && (
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Amount</span>
            <span className="font-bold text-lg text-white">
              {formatRupees(Math.abs(preview.amount_minor))}
            </span>
          </div>
        )}

        {preview.category && (
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Category</span>
            <span className="font-medium text-slate-200">{preview.category}</span>
          </div>
        )}

        {preview.account && (
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Account</span>
            <span className="font-medium text-slate-200">
              {preview.account}
              {preview.to_account && (
                <> <ArrowRight size={12} className="inline mx-1" /> {preview.to_account}</>
              )}
            </span>
          </div>
        )}

        {preview.payee && (
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Payee</span>
            <span className="font-medium text-slate-200">{preview.payee}</span>
          </div>
        )}

        {preview.goal && (
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Goal</span>
            <span className="font-medium text-cyan-300">{preview.goal}</span>
          </div>
        )}

        {preview.txn_date && (
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Date</span>
            <span className="font-medium text-slate-300">{formatDate(preview.txn_date)}</span>
          </div>
        )}
      </div>

      <div className="flex items-center gap-2 pt-2">
        <button
          onClick={handleConfirm}
          disabled={submitting}
          className="btn btn-primary flex-1 py-2 text-xs"
        >
          <CheckCircle2 size={14} />
          Confirm
        </button>
        <button
          onClick={handleCancel}
          disabled={submitting}
          className="btn btn-danger py-2 text-xs"
        >
          <XCircle size={14} />
          Cancel
        </button>
      </div>
    </div>
  );
}

