export default function LeadFlowLogo({ size = 'md', showTagline = true, lightMode = false }) {
  const iconSizes = {
    sm: 'w-7 h-7',
    md: 'w-9 h-9 sm:w-10 sm:h-10',
    lg: 'w-12 h-12 sm:w-14 sm:h-14',
  };

  const textSizes = {
    sm: 'text-base font-bold',
    md: 'text-lg sm:text-xl font-extrabold',
    lg: 'text-2xl sm:text-3xl font-extrabold',
  };

  return (
    <div className="flex items-center gap-2.5 sm:gap-3 group">
      {/* Luxury Brand Waveform Icon */}
      <div 
        className={`relative ${iconSizes[size]} rounded-xl sm:rounded-2xl p-[1.5px] bg-gradient-to-tr from-[#7C3AED] via-[#D4AF37] to-[#F2D78B] shadow-sm shadow-[#D4AF37]/20 group-hover:shadow-md group-hover:shadow-[#7C3AED]/30 transition-all duration-300`}
      >
        <div className="w-full h-full rounded-[10px] sm:rounded-[14px] bg-[#17132E] flex items-center justify-center relative overflow-hidden">
          {/* Subtle gold sheen overlay */}
          <div className="absolute inset-0 bg-gradient-to-tr from-[#7C3AED]/20 via-transparent to-[#D4AF37]/20" />
          
          {/* Audio Waveform Bars with Gold Center */}
          <div className="flex items-center gap-1 z-10 px-1.5">
            <span className="w-[2.5px] h-3 bg-[#B49AFF] rounded-full group-hover:h-3.5 transition-all" />
            <span className="w-[2.5px] h-5 bg-[#F2D78B] rounded-full group-hover:h-5.5 transition-all shadow-xs shadow-[#D4AF37]" />
            <span className="w-[3px] h-6 bg-gradient-to-b from-[#F8E6B6] via-[#D4AF37] to-[#91671A] rounded-full group-hover:h-7 transition-all" />
            <span className="w-[2.5px] h-5 bg-[#F2D78B] rounded-full group-hover:h-5.5 transition-all shadow-xs shadow-[#D4AF37]" />
            <span className="w-[2.5px] h-3 bg-[#B49AFF] rounded-full group-hover:h-3.5 transition-all" />
          </div>
        </div>
      </div>

      {/* Brand Typography */}
      <div>
        <div className="flex items-center gap-1.5">
          <span className={`${textSizes[size]} tracking-tight ${lightMode ? 'text-[#17132E]' : 'text-white'}`}>
            LeadFlow
          </span>
          <span className={`${textSizes[size]} bg-gradient-to-r from-[#F8E6B6] via-[#D4AF37] to-[#F2D78B] bg-clip-text text-transparent font-black tracking-wider`}>
            AI
          </span>
        </div>
        {showTagline && (
          <p className={`text-[10px] sm:text-[11px] font-medium tracking-wide ${lightMode ? 'text-[#77718B]' : 'text-[#B49AFF]/90'}`}>
            Voice-first Real Estate CRM
          </p>
        )}
      </div>
    </div>
  );
}
