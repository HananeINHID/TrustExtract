import { Logo } from "../components/branding/Logo";

export function RegisterPage() {
  return (
    <div className="min-h-screen bg-[#20201E] flex items-center justify-center px-6">
      <div className="w-full max-w-sm">
        <div className="mb-10 text-center">
          <Logo size={36} showTagline />
        </div>
        <div className="border border-[#D8CDBD]/20 rounded-sm p-8 bg-[#FFFEF8]/5">
          <p className="font-editorial text-2xl font-light text-[#FFFEF8] mb-2">Create account</p>
          <p className="text-sm text-[#D8CDBD] mb-6">Firebase Authentication is not configured yet. Use Demo Mode to explore TrustExtract.</p>
          <a
            href="/"
            className="block w-full text-center bg-[#842D42] text-[#FFFEF8] py-2.5 rounded text-sm font-interface hover:bg-[#6E2537] transition-colors"
          >
            Continue in Demo Mode →
          </a>
        </div>
      </div>
    </div>
  );
}
