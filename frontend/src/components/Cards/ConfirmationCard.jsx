import React, { useState } from 'react';
import { formatRupees, formatDate } from '../../utils/format';
import { Check, X, AlertTriangle, ArrowRight } from 'lucide-react';

export default function ConfirmationCard({ data, onAction }) {
  const [submitting, setSubmitting] = useState(false);
  const [resolved, setResolved] = useState(null);

  const { pending_action_id, action, preview = {}, warning } = data;
  const actionTitle = action ? action.replace('propose_', '').replace('_', ' ') : 'new entry';

  const handleConfirm = async () => {
    setSubmitting(true);
    try {
      await onAction('confirm', { actionId: pending_action_id, pending_action_id });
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
      await onAction('cancel', { actionId: pending_action_id, pending_action_id });
      setResolved('cancelled');
    } catch (err) {
      console.error(err);
    } finally {
      setSubmitting(false);
    }
  };

  if (resolved === 'confirmed') {
    return (
      <div className="bg-[#E3F1EA] border border-[#1F6F54]/30 rounded-[20px] p-4 flex items-center gap-3 text-[#14573F] text-[15px] font-medium shadow-xs">
        <div className="w-7 h-7 rounded-full bg-[#1F6F54] text-white flex items-center justify-center flex-none">
          <Check size={16} strokeWidth={2.4} />
        </div>
        <span>Confirmed and saved to your records.</span>
      </div>
    );
  }

  if (resolved === 'cancelled') {
    return (
      <div className="bg-[#F4F0E6] border border-[#E7E1D6] rounded-[20px] p-4 flex items-center gap-3 text-[#5A6560] text-[15px] font-medium shadow-xs">
        <div className="w-7 h-7 rounded-full bg-[#E7E1D6] text-[#5A6560] flex items-center justify-center flex-none">
          <X size={16} strokeWidth={2.4} />
        </div>
        <span>Draft discarded. Nothing was changed.</span>
      </div>
    );
  }

  return (
    <section
      aria-label="Confirm new action"
      className="bg-white border border-[#E7E1D6] rounded-[20px] p-4 flex flex-col gap-3.5 shadow-sm animate-fade-in text-[#1D2A24]"
    >
      {/* Status Header */}
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold bg-[#F4F0E6] text-[#1D2A24] px-2.5 py-1 rounded-full capitalize">
          {actionTitle}
        </span>
        <span className="text-xs text-[#5A6560]">Not saved yet</span>
      </div>

      {/* Primary Value */}
      <div>
        <div className="text-[32px] font-bold leading-tight text-[#1D2A24]">
          {preview.amount_minor != null
            ? formatRupees(Math.abs(preview.amount_minor))
            : preview.target_amount_minor != null
            ? formatRupees(Math.abs(preview.target_amount_minor))
            : preview.name || 'Proposal'}
        </div>
        {(preview.payee || preview.note) && (
          <div className="text-[14px] text-[#5A6560]">
            {preview.payee ? `at ${preview.payee}` : preview.note}
          </div>
        )}
      </div>

      {/* Key-Value Details */}
      <div className="flex flex-col">
        {preview.category && (
          <div className="flex justify-between items-center h-9 border-t border-[#EFEAE0] text-[14px]">
            <span className="text-[#5A6560]">Category</span>
            <span className="font-semibold text-[#1D2A24]">{preview.category}</span>
          </div>
        )}

        {preview.account && (
          <div className="flex justify-between items-center h-9 border-t border-[#EFEAE0] text-[14px]">
            <span className="text-[#5A6560]">Account</span>
            <span className="font-semibold text-[#1D2A24]">
              {preview.account}
              {preview.to_account && (
                <> <ArrowRight size={12} className="inline mx-1" /> {preview.to_account}</>
              )}
            </span>
          </div>
        )}

        {preview.goal && (
          <div className="flex justify-between items-center h-9 border-t border-[#EFEAE0] text-[14px]">
            <span className="text-[#5A6560]">Goal</span>
            <span className="font-semibold text-[#14573F]">{preview.goal}</span>
          </div>
        )}

        <div className="flex justify-between items-center h-9 border-t border-[#EFEAE0] text-[14px]">
          <span className="text-[#5A6560]">Date</span>
          <span className="font-semibold text-[#1D2A24]">
            {preview.date ? formatDate(preview.date) : 'Today'}
          </span>
        </div>
      </div>

      {/* Warning or Alert banner */}
      {warning && (
        <div
          className={`rounded-[14px] p-3 flex flex-col gap-1.5 text-xs font-semibold ${
            warning.includes('Alert') || warning.includes('exceed')
              ? 'bg-[#FDE8E8] border border-[#F8B4B4] text-[#9B1C1C]'
              : 'bg-[#FBEFD5] border border-[#F2DDB0] text-[#7A4A00]'
          }`}
        >
          <div className="flex items-center gap-1.5 leading-relaxed">
            <AlertTriangle size={15} className="shrink-0" />
            <span>{warning}</span>
          </div>
        </div>
      )}

      {/* Action Buttons */}
      <div className="flex gap-2 pt-1">
        <button
          type="button"
          disabled={submitting}
          onClick={handleConfirm}
          className="flex-1 h-12 rounded-full border-none bg-[#1F6F54] hover:bg-[#185943] text-white text-[15px] font-semibold cursor-pointer transition-all active:scale-95 disabled:opacity-50 flex items-center justify-center gap-1.5 shadow-sm"
        >
          {submitting ? 'Saving...' : 'Confirm'}
        </button>

        <button
          type="button"
          disabled={submitting}
          onClick={handleCancel}
          className="h-12 px-5 rounded-full border border-[#CFC7B6] bg-white hover:bg-[#F4F0E6] text-[#1D2A24] text-[15px] font-medium cursor-pointer transition-all active:scale-95 disabled:opacity-50"
        >
          Cancel
        </button>
      </div>
    </section>
  );
}
