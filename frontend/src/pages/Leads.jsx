import { useState, useEffect } from 'react';
import { 
  Users, 
  Search, 
  MapPin, 
  Phone, 
  Filter, 
  Plus, 
  Trash2, 
  CheckCircle2, 
  X,
  Mic
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { getLeads, createLead, updateLead, deleteLead } from '../api/client';

export default function Leads() {
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [formSubmitting, setFormSubmitting] = useState(false);
  const [actionSuccess, setActionSuccess] = useState('');

  // Form State for Adding Lead
  const [formData, setFormData] = useState({
    customer_name: '',
    phone: '',
    property_type: 'Apartment',
    configuration: '3 BHK',
    location: '',
    budget_inr: '',
    requirements: '',
    status: 'HOT',
  });

  const refreshLeads = async () => {
    try {
      const params = {};
      if (statusFilter !== 'ALL') params.status = statusFilter;
      const data = await getLeads(params);
      setLeads(data);
      setLoading(false);
    } catch (err) {
      console.error('Failed to fetch leads:', err);
      setLoading(false);
    }
  };

  useEffect(() => {
    let ignore = false;
    const fetchInitial = async () => {
      setLoading(true);
      try {
        const params = {};
        if (statusFilter !== 'ALL') params.status = statusFilter;
        const data = await getLeads(params);
        if (!ignore) setLeads(data);
      } catch (err) {
        console.error('Failed to load leads:', err);
      } finally {
        if (!ignore) setLoading(false);
      }
    };

    fetchInitial();

    const handleUpdate = () => {
      const params = {};
      if (statusFilter !== 'ALL') params.status = statusFilter;
      getLeads(params).then((data) => {
        if (!ignore) setLeads(data);
      }).catch(console.error);
    };

    window.addEventListener('crm-data-updated', handleUpdate);
    return () => {
      ignore = true;
      window.removeEventListener('crm-data-updated', handleUpdate);
    };
  }, [statusFilter]);

  const handleStatusChange = async (leadId, newStatus) => {
    try {
      await updateLead(leadId, { status: newStatus });
      setActionSuccess(`Updated status to ${newStatus}`);
      setTimeout(() => setActionSuccess(''), 3000);
      await refreshLeads();
    } catch (err) {
      console.error('Failed to update status:', err);
    }
  };

  const handleDeleteLead = async (leadId, name) => {
    if (!window.confirm(`Are you sure you want to delete lead for ${name}?`)) return;
    try {
      await deleteLead(leadId);
      setActionSuccess(`Deleted lead for ${name}`);
      setTimeout(() => setActionSuccess(''), 3000);
      await refreshLeads();
    } catch (err) {
      console.error('Failed to delete lead:', err);
    }
  };

  const handleCreateLead = async (e) => {
    e.preventDefault();
    if (!formData.customer_name.trim()) return;

    try {
      setFormSubmitting(true);
      const payload = {
        ...formData,
        budget_inr: formData.budget_inr ? parseFloat(formData.budget_inr) : null,
      };
      await createLead(payload);
      setIsModalOpen(false);
      setFormData({
        customer_name: '',
        phone: '',
        property_type: 'Apartment',
        configuration: '3 BHK',
        location: '',
        budget_inr: '',
        requirements: '',
        status: 'HOT',
      });
      setActionSuccess('Lead successfully added to your CRM ledger');
      setTimeout(() => setActionSuccess(''), 3000);
      await refreshLeads();
    } catch (err) {
      console.error('Failed to create lead:', err);
      alert('Error saving lead. Please check input values.');
    } finally {
      setFormSubmitting(false);
    }
  };

  const filteredLeads = leads.filter((lead) => {
    const s = searchTerm.toLowerCase();
    return (
      (lead.customer_name || '').toLowerCase().includes(s) ||
      (lead.location || '').toLowerCase().includes(s) ||
      (lead.configuration || '').toLowerCase().includes(s) ||
      (lead.requirements || '').toLowerCase().includes(s)
    );
  });

  return (
    <div className="space-y-8 animate-in fade-in duration-300">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-[#D4AF37]/20">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#17132E]">
              Leads
            </h1>
            <span className="w-2.5 h-2.5 rounded-full bg-[#D4AF37]" />
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setIsModalOpen(true)}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs sm:text-sm font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-98"
          >
            <Plus className="w-4 h-4 text-[#17132E]" />
            <span>Add New Lead</span>
          </button>
        </div>
      </div>

      {actionSuccess && (
        <div className="bg-[#17132E] border border-[#D4AF37]/40 text-[#F2D78B] text-xs px-5 py-3 rounded-2xl font-bold flex items-center gap-2.5 shadow-md">
          <CheckCircle2 className="w-4 h-4 text-[#D4AF37] shrink-0" />
          <span>{actionSuccess}</span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-white rounded-3xl border border-slate-200/90 p-5 shadow-luxury flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="relative w-full sm:w-96">
          <Search className="w-4 h-4 text-[#77718B] absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search by client name, location, requirements..."
            className="w-full pl-10 pr-4 py-2.5 text-xs rounded-xl border border-slate-200 bg-[#FAF9F6] text-[#171717] placeholder-[#77718B] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none transition-all"
          />
        </div>

        <div className="flex items-center gap-2 w-full sm:w-auto self-end">
          <Filter className="w-4 h-4 text-[#7C3AED]" />
          <span className="text-xs font-bold text-[#77718B]">Filter Status:</span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="text-xs font-bold rounded-xl border border-slate-200 bg-[#FAF9F6] px-3.5 py-2 text-[#17132E] focus:border-[#D4AF37] focus:outline-none transition-all"
          >
            <option value="ALL">All Portfolio (Default)</option>
            <option value="HOT">HOT Deals</option>
            <option value="WARM">WARM Prospects</option>
            <option value="NEW">NEW Inquiries</option>
            <option value="CONTACTED">CONTACTED (Site Visit)</option>
            <option value="CLOSED_WON">CLOSED_WON</option>
            <option value="COLD">COLD / Archived</option>
          </select>
        </div>
      </div>

      {/* Leads Table & Cards Container */}
      <div className="bg-white rounded-3xl border border-slate-200/90 shadow-luxury overflow-hidden">
        {loading ? (
          <p className="text-xs text-[#77718B] py-16 text-center">Loading client ledger...</p>
        ) : filteredLeads.length === 0 ? (
          <div className="py-20 px-4 text-center space-y-4">
            <div className="w-16 h-16 rounded-full bg-[#EAE2FF] text-[#7C3AED] flex items-center justify-center mx-auto shadow-inner">
              <Users className="w-8 h-8" />
            </div>
            <div className="space-y-1">
              <h3 className="text-base font-extrabold text-[#17132E]">No leads match your filter</h3>
              <p className="text-xs text-[#77718B] max-w-sm mx-auto leading-relaxed">
                Start by speaking or dictating a client conversation, or click Add New Lead above.
              </p>
            </div>
            <div className="pt-2 flex items-center justify-center gap-3">
              <Link
                to="/voice"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all"
              >
                <Mic className="w-4 h-4 text-[#17132E]" />
                <span>Dictate Client Note</span>
              </Link>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#17132E] text-[#F2D78B] font-bold uppercase tracking-wider text-[10px]">
                <tr>
                  <th className="py-4 px-6">Client / Prospect</th>
                  <th className="py-4 px-4">Requirement</th>
                  <th className="py-4 px-4">Location</th>
                  <th className="py-4 px-4">Budget</th>
                  <th className="py-4 px-4">Status</th>
                  <th className="py-4 px-4">Contact</th>
                  <th className="py-4 px-6 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredLeads.map((lead) => (
                  <tr key={lead.lead_id} className="hover:bg-[#FAF9F6] transition-colors group">
                    <td className="py-4 px-6">
                      <div className="space-y-0.5">
                        <span className="font-extrabold text-sm text-[#17132E] group-hover:text-[#7C3AED] transition-colors block">
                          {lead.customer_name}
                        </span>
                        <span className="text-[10px] text-[#77718B] font-medium">ID: {lead.lead_id}</span>
                      </div>
                    </td>

                    <td className="py-4 px-4 font-bold text-[#17132E]">
                      <span className="bg-[#FAF9F6] border border-slate-200 px-2.5 py-1 rounded-lg">
                        {lead.configuration || lead.property_type}
                      </span>
                    </td>

                    <td className="py-4 px-4 text-[#77718B]">
                      <span className="flex items-center gap-1.5 font-medium">
                        <MapPin className="w-3.5 h-3.5 text-[#7C3AED]" />
                        <span>{lead.location || 'Local area'}</span>
                      </span>
                    </td>

                    <td className="py-4 px-4">
                      <span className="font-extrabold text-[#17132E] text-xs">
                        {lead.budget_formatted || 'Not specified'}
                      </span>
                    </td>

                    <td className="py-4 px-4">
                      <select
                        value={lead.status}
                        onChange={(e) => handleStatusChange(lead.lead_id, e.target.value)}
                        className={`text-[11px] font-black uppercase px-2.5 py-1 rounded-full border outline-none cursor-pointer ${
                          lead.status === 'HOT'
                            ? 'bg-rose-50 text-rose-700 border-rose-300'
                            : lead.status === 'WARM'
                            ? 'bg-[#D4AF37]/15 text-[#91671A] border-[#D4AF37]/40'
                            : lead.status === 'CLOSED_WON'
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-300'
                            : 'bg-[#7C3AED]/10 text-[#7C3AED] border-[#7C3AED]/30'
                        }`}
                      >
                        <option value="HOT">HOT</option>
                        <option value="WARM">WARM</option>
                        <option value="NEW">NEW</option>
                        <option value="CONTACTED">CONTACTED</option>
                        <option value="CLOSED_WON">CLOSED_WON</option>
                        <option value="COLD">COLD</option>
                      </select>
                    </td>

                    <td className="py-4 px-4 text-[#77718B]">
                      <span className="flex items-center gap-1 font-medium">
                        <Phone className="w-3.5 h-3.5 text-slate-400" />
                        <span>{lead.phone || 'On File'}</span>
                      </span>
                    </td>

                    <td className="py-4 px-6 text-right">
                      <button
                        type="button"
                        onClick={() => handleDeleteLead(lead.lead_id, lead.customer_name)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-all"
                        title="Delete Lead"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Luxury Add Lead Modal Dialog */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#17132E]/60 backdrop-blur-sm animate-in fade-in">
          <div className="bg-white rounded-3xl border border-[#D4AF37]/30 max-w-lg w-full p-6 sm:p-8 shadow-2xl space-y-6 relative">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div className="flex items-center gap-2.5">
                <div className="p-2.5 rounded-2xl bg-[#17132E] text-[#F2D78B]">
                  <Plus className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-lg font-extrabold text-[#17132E]">Create New Lead</h3>
                  <p className="text-xs text-[#77718B]">Saves directly to your MongoDB Atlas database</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setIsModalOpen(false)}
                className="p-2 rounded-xl text-slate-400 hover:text-[#17132E] hover:bg-slate-100 transition-all"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleCreateLead} className="space-y-4">
              <div className="space-y-1">
                <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                  Customer / Prospect Name *
                </label>
                <input
                  type="text"
                  required
                  value={formData.customer_name}
                  onChange={(e) => setFormData({ ...formData, customer_name: e.target.value })}
                  placeholder="e.g. Ramesh Garu, Amit Sharma, Lakshmi Reddy"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                    Phone Number
                  </label>
                  <input
                    type="text"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    placeholder="+91 98480 12345"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                    Configuration
                  </label>
                  <input
                    type="text"
                    value={formData.configuration}
                    onChange={(e) => setFormData({ ...formData, configuration: e.target.value })}
                    placeholder="3 BHK, 1500 sqft Shop, Villa Plot"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                    Target Locality
                  </label>
                  <input
                    type="text"
                    value={formData.location}
                    onChange={(e) => setFormData({ ...formData, location: e.target.value })}
                    placeholder="Madhapur, Tellapur, Benz Circle"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                    Budget in INR (Numeric)
                  </label>
                  <input
                    type="number"
                    value={formData.budget_inr}
                    onChange={(e) => setFormData({ ...formData, budget_inr: e.target.value })}
                    placeholder="e.g. 13500000 for 1.35 Cr"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-[11px] font-bold uppercase tracking-wider text-[#17132E]">
                  Requirements & Specifications
                </label>
                <textarea
                  rows={3}
                  value={formData.requirements}
                  onChange={(e) => setFormData({ ...formData, requirements: e.target.value })}
                  placeholder="Gated community, corner plot, east facing, immediate registration..."
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-[#171717] bg-[#FAF9F6] focus:bg-white focus:border-[#D4AF37] focus:ring-2 focus:ring-[#D4AF37]/20 focus:outline-none"
                />
              </div>

              <div className="pt-3 flex items-center justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2.5 rounded-xl text-xs font-bold text-[#77718B] hover:text-[#17132E] hover:bg-slate-100 transition-all"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={formSubmitting}
                  className="px-6 py-2.5 rounded-xl text-xs font-extrabold text-[#17132E] bg-gold-metallic bg-gold-metallic-hover shadow-gold-button transition-all transform active:scale-98"
                >
                  {formSubmitting ? 'Saving to Database...' : 'Commit Lead'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
