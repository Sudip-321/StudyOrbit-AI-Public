import React, { useState, useEffect } from 'react';
import {
  Orbit,
  Mail,
  Lock,
  User,
  GraduationCap,
  Eye,
  EyeOff,
  ArrowRight,
  AlertCircle,
  CheckCircle2,
  Clock,
  RefreshCw,
  Send,
} from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Card } from '../components/ui/Card';
import { Modal } from '../components/ui/Modal';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface AuthPageProps {
  onNavigate: (page: NavPageId) => void;
}

export const AuthPage: React.FC<AuthPageProps> = ({ onNavigate }) => {
  const {
    login,
    register,
    requestPasswordReset,
    confirmPasswordReset,
    verifyEmail,
    resendVerification,
    emailVerificationRequired,
    passwordResetEnabled,
  } = useAuth();
  const { showToast } = useToast();

  const [mode, setMode] = useState<'signin' | 'signup' | 'check-inbox' | 'verify-email'>(() => {
    try {
      const initMode = sessionStorage.getItem('studyorbit_auth_initial_mode');
      if (initMode === 'signup') {
        sessionStorage.removeItem('studyorbit_auth_initial_mode');
        return 'signup';
      }
    } catch {
      // ignore storage errors
    }
    return 'signin';
  });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isUnverifiedError, setIsUnverifiedError] = useState(false);

  // Form Fields
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [name, setName] = useState('');
  const [course, setCourse] = useState('B.Tech Computer Science & Engineering');
  const [university, setUniversity] = useState('');
  const [semester, setSemester] = useState('7th Semester');
  const [academicYear, setAcademicYear] = useState('Final Year');
  const [acceptTerms, setAcceptTerms] = useState(false);

  // Email Verification State
  const [verificationEmail, setVerificationEmail] = useState('');
  const [resendCooldown, setResendCooldown] = useState(0);
  const [isResending, setIsResending] = useState(false);
  const [verifyStatus, setVerifyStatus] = useState<'loading' | 'success' | 'expired' | 'invalid' | 'error'>('loading');
  const [verifyMessage, setVerifyMessage] = useState('');

  // Password Reset Modal State
  const [showResetModal, setShowResetModal] = useState(false);
  const [resetEmail, setResetEmail] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [isResetStepToken, setIsResetStepToken] = useState(false);
  const [isResetting, setIsResetting] = useState(false);
  const [resetModalError, setResetModalError] = useState<string | null>(null);

  // Cooldown countdown timer
  useEffect(() => {
    if (resendCooldown <= 0) return;
    const interval = setInterval(() => {
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(interval);
  }, [resendCooldown]);

  // Detect token or route from URL query or hash
  useEffect(() => {
    const hash = window.location.hash;

    // 1. Email verification link: #/verify-email?token=... (only when enabled)
    if (emailVerificationRequired && (hash.includes('verify-email') || hash.includes('token='))) {
      const queryIdx = hash.indexOf('?');
      if (queryIdx !== -1) {
        const params = new URLSearchParams(hash.substring(queryIdx));
        const token = params.get('token');
        if (token) {
          setMode('verify-email');
          handleTriggerVerification(token);
          return;
        }
      }
    }

    // 2. Check inbox route: #/check-inbox?email=... (only when enabled)
    if (emailVerificationRequired && hash.includes('check-inbox')) {
      const queryIdx = hash.indexOf('?');
      if (queryIdx !== -1) {
        const params = new URLSearchParams(hash.substring(queryIdx));
        const emailParam = params.get('email');
        if (emailParam) setVerificationEmail(emailParam);
      }
      setMode('check-inbox');
      return;
    }

    // 3. Password reset link: #/login?reset_token=...
    if (hash.includes('reset_token=')) {
      const params = new URLSearchParams(hash.substring(hash.indexOf('?')));
      const token = params.get('reset_token');
      const emailParam = params.get('email');
      if (token) {
        setResetToken(token);
        if (emailParam) setResetEmail(emailParam);
        setIsResetStepToken(true);
        setShowResetModal(true);
      }
    }
  }, [emailVerificationRequired]);

  const handleTriggerVerification = async (token: string) => {
    setVerifyStatus('loading');
    setVerifyMessage('Validating your email verification token with StudyOrbit AI...');
    try {
      const userSummary = await verifyEmail(token);
      setVerifyStatus('success');
      setVerifyMessage('Your email address has been verified successfully!');
      setEmail(userSummary.email);
      showToast('success', 'Email Verified', 'Your StudyOrbit AI account is now active.');
    } catch (err: any) {
      const errCode = err?.code || err?.error?.code;
      if (errCode === 'TOKEN_EXPIRED') {
        setVerifyStatus('expired');
        setVerifyMessage('This verification link has expired (links are valid for 24 hours).');
      } else if (errCode === 'TOKEN_ALREADY_USED') {
        setVerifyStatus('invalid');
        setVerifyMessage('This verification link has already been used. If your account is verified, you can sign in directly.');
      } else {
        setVerifyStatus('invalid');
        setVerifyMessage(err?.message || 'The verification link is invalid or malformed.');
      }
    }
  };

  const handleResendVerification = async (targetEmail?: string) => {
    const emailToUse = (targetEmail || verificationEmail || email).trim();
    if (!emailToUse) {
      showToast('error', 'Email Required', 'Please enter your registered email address.');
      return;
    }
    if (resendCooldown > 0) return;

    setIsResending(true);
    try {
      await resendVerification(emailToUse);
      setResendCooldown(60);
      showToast(
        'success',
        'Verification Dispatched',
        `A single-use verification link has been sent to ${emailToUse}.`
      );
    } catch (err: any) {
      if (err.statusCode === 429) {
        const retryAfter = err.details?.retry_after_seconds || 60;
        setResendCooldown(retryAfter);
        showToast('warning', 'Please Wait', `Please wait ${retryAfter} seconds before requesting another email.`);
      } else {
        showToast('error', 'Resend Failed', err.message || 'Unable to dispatch verification email.');
      }
    } finally {
      setIsResending(false);
    }
  };

  const handleTabSwitch = (newMode: 'signin' | 'signup') => {
    setMode(newMode);
    setErrorMessage(null);
    setIsUnverifiedError(false);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    setIsUnverifiedError(false);

    // Client-side Validations
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setErrorMessage('Please enter your email address.');
      return;
    }

    if (!password) {
      setErrorMessage('Please enter your password.');
      return;
    }

    if (mode === 'signup') {
      if (!name.trim()) {
        setErrorMessage('Please enter your full name.');
        return;
      }
      if (password.length < 8) {
        setErrorMessage('Password must be at least 8 characters long.');
        return;
      }
      if (password !== confirmPassword) {
        setErrorMessage('Passwords do not match.');
        return;
      }
      if (!acceptTerms) {
        setErrorMessage('Please accept the Terms of Service to create your account.');
        return;
      }
    }

    setIsLoading(true);

    try {
      if (mode === 'signin') {
        // Authenticate with real backend
        const userSummary = await login(trimmedEmail, password);
        showToast('success', 'Authentication Successful', `Welcome back, ${userSummary.full_name}!`);

        if (userSummary.role === 'admin') {
          onNavigate('admin');
        } else if (userSummary.onboarding_completed) {
          onNavigate('dashboard');
        } else {
          onNavigate('onboarding');
        }
      } else {
        // Register new student account in PostgreSQL
        const resp = await register({
          email: trimmedEmail,
          password,
          full_name: name.trim(),
          course: course.trim() || 'Computer Science & Engineering',
          university: university.trim(),
          semester,
          academic_year: academicYear,
        });

        // If access token is absent, verification is required by backend
        if (!resp.access_token) {
          setVerificationEmail(trimmedEmail);
          setMode('check-inbox');
          setResendCooldown(60);
          showToast(
            'info',
            'Verification Required',
            `A verification email has been dispatched to ${trimmedEmail}. Please verify before logging in.`
          );
        } else {
          // Immediate login granted (Requirement 2)
          showToast(
            'success',
            'Account Created',
            `Welcome to StudyOrbit AI, ${name.trim()}! Please complete your academic profile.`
          );
          onNavigate('onboarding');
        }
      }
    } catch (err: any) {
      const errCode = err?.code || err?.error?.code;
      let displayMsg = 'Authentication failed. Please verify your connection.';

      if (errCode === 'EMAIL_NOT_VERIFIED' || (err.statusCode === 403 && err.message?.toLowerCase().includes('verified'))) {
        setVerificationEmail(trimmedEmail);
        setIsUnverifiedError(true);
        displayMsg = 'Your email address has not been verified yet. Please check your inbox or request a new verification link.';
      } else if (err.statusCode === 401) {
        displayMsg = 'Invalid email or password. Please verify your credentials or register.';
      } else if (err.statusCode === 403) {
        displayMsg = err.message || 'Your account has been deactivated. Please contact administration.';
      } else if (err.statusCode === 409) {
        displayMsg = 'An account with this email already exists. Please sign in instead.';
      } else if (err.message) {
        displayMsg = err.message;
      }
      setErrorMessage(displayMsg);
      showToast('error', 'Authentication Failed', displayMsg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleRequestPasswordReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setResetModalError(null);
    if (!resetEmail.trim()) {
      setResetModalError('Please enter your registered email address.');
      return;
    }
    setIsResetting(true);
    try {
      await requestPasswordReset(resetEmail.trim());
      showToast(
        'success',
        'Reset Instructions Sent',
        'If an account exists, password recovery instructions were dispatched.'
      );
      setIsResetStepToken(true);
    } catch (err: any) {
      setResetModalError(err.message || 'Could not send reset instructions. Please verify email.');
    } finally {
      setIsResetting(false);
    }
  };

  const handleConfirmPasswordReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setResetModalError(null);
    if (!resetToken.trim() || !newPassword) {
      setResetModalError('Please enter both the reset token and your new password.');
      return;
    }
    if (newPassword.length < 8) {
      setResetModalError('Password must be at least 8 characters long.');
      return;
    }
    if (newPassword !== confirmNewPassword) {
      setResetModalError('Passwords do not match.');
      return;
    }
    setIsResetting(true);
    try {
      await confirmPasswordReset(resetToken.trim(), newPassword);
      showToast('success', 'Password Updated', 'Your password has been reset. Please sign in.');
      setShowResetModal(false);
      setIsResetStepToken(false);
      setPassword('');
      setConfirmPassword('');
      setMode('signin');
    } catch (err: any) {
      setResetModalError(err.message || 'Invalid or expired reset token. Please request a new link.');
    } finally {
      setIsResetting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 sm:p-6 bg-slate-50 dark:bg-[#0F172A] relative overflow-hidden">
      {/* Subtle Background Radial */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-gradient-to-tr from-indigo-500/10 via-violet-500/10 to-transparent blur-3xl pointer-events-none rounded-full" />

      <div className="w-full max-w-md relative z-10 space-y-6">
        {/* Brand Header */}
        <div className="text-center space-y-2">
          <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-tr from-indigo-600 via-indigo-500 to-violet-500 shadow-xl shadow-indigo-500/25 mx-auto">
            <Orbit className="h-6 w-6 text-white" />
          </div>
          <h2 className="font-heading text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {mode === 'signin'
              ? 'Sign in to StudyOrbit AI'
              : mode === 'signup'
              ? 'Create Student Account'
              : mode === 'check-inbox'
              ? 'Verify Your Email'
              : 'Email Verification'}
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Your Intelligent Learning Companion
          </p>
          <div>
            <button
              type="button"
              onClick={() => onNavigate('landing')}
              className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
            >
              &larr; Explore StudyOrbit AI
            </button>
          </div>
        </div>

        {/* Auth Form Card */}
        <Card className="border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/90 shadow-2xl p-6 sm:p-8">
          {emailVerificationRequired && mode === 'check-inbox' ? (
            <div className="space-y-6 text-center py-2 animate-in fade-in duration-300">
              <div className="inline-flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-800 shadow-md mx-auto">
                <Mail className="h-8 w-8" />
              </div>

              <div className="space-y-2">
                <h3 className="text-xl font-bold text-slate-900 dark:text-white">
                  Check Your Email
                </h3>
                <p className="text-xs text-slate-600 dark:text-slate-300 max-w-sm mx-auto leading-relaxed">
                  We&apos;ve sent a single-use verification link to:
                </p>
                <div className="inline-block px-3 py-1.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/80 border border-indigo-200 dark:border-indigo-800 text-xs font-mono font-bold text-indigo-700 dark:text-indigo-300">
                  {verificationEmail || email}
                </div>
                <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto pt-1">
                  Click the link inside the email to activate your account. Links expire after 24 hours.
                </p>
              </div>

              <div className="space-y-3 pt-2">
                <Button
                  type="button"
                  variant="primary"
                  size="md"
                  className="w-full font-bold shadow-md shadow-indigo-500/20"
                  onClick={() => handleResendVerification(verificationEmail || email)}
                  disabled={resendCooldown > 0 || isResending}
                  isLoading={isResending}
                >
                  <RefreshCw className={`h-4 w-4 mr-2 ${isResending ? 'animate-spin' : ''}`} />
                  {resendCooldown > 0 ? `Resend Link in ${resendCooldown}s` : 'Resend Verification Link'}
                </Button>

                <Button
                  type="button"
                  variant="outline"
                  size="md"
                  className="w-full text-xs font-semibold"
                  onClick={() => handleTabSwitch('signin')}
                >
                  Return to Sign In
                </Button>
              </div>
            </div>
          ) : emailVerificationRequired && mode === 'verify-email' ? (
            <div className="space-y-6 text-center py-2 animate-in fade-in duration-300">
              {verifyStatus === 'loading' && (
                <div className="space-y-4 py-6">
                  <div className="inline-flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-800 shadow-md mx-auto">
                    <RefreshCw className="h-8 w-8 animate-spin" />
                  </div>
                  <div className="space-y-1">
                    <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                      Verifying Your Email
                    </h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Please wait while StudyOrbit AI validates your verification token...
                    </p>
                  </div>
                </div>
              )}

              {verifyStatus === 'success' && (
                <div className="space-y-4 py-2">
                  <div className="inline-flex h-16 w-16 items-center justify-center rounded-2xl bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800 shadow-md mx-auto">
                    <CheckCircle2 className="h-8 w-8" />
                  </div>
                  <div className="space-y-2">
                    <h3 className="text-xl font-bold text-slate-900 dark:text-white">
                      Email Verified Successfully!
                    </h3>
                    <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                      Your StudyOrbit AI account is now active and in good standing. You can now sign in to configure your academic calendar and study schedule.
                    </p>
                  </div>
                  <Button
                    type="button"
                    variant="primary"
                    size="lg"
                    className="w-full font-bold shadow-md shadow-emerald-500/20 mt-4"
                    onClick={() => {
                      handleTabSwitch('signin');
                    }}
                  >
                    Sign In to Your Account
                    <ArrowRight className="h-4 w-4 ml-2" />
                  </Button>
                </div>
              )}

              {verifyStatus === 'expired' && (
                <div className="space-y-4 py-2">
                  <div className="inline-flex h-16 w-16 items-center justify-center rounded-2xl bg-amber-50 dark:bg-amber-950/60 text-amber-600 dark:text-amber-400 border border-amber-200 dark:border-amber-800 shadow-md mx-auto">
                    <Clock className="h-8 w-8" />
                  </div>
                  <div className="space-y-2">
                    <h3 className="text-xl font-bold text-slate-900 dark:text-white">
                      Verification Link Expired
                    </h3>
                    <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                      For security, email verification links expire after 24 hours. Enter your registered email address below to receive a fresh link.
                    </p>
                  </div>
                  <div className="space-y-3 pt-2 text-left">
                    <Input
                      label="Email Address"
                      type="email"
                      value={verificationEmail || email}
                      onChange={(e) => setVerificationEmail(e.target.value)}
                      placeholder="e.g. sudip@university.edu"
                    />
                    <Button
                      type="button"
                      variant="primary"
                      size="md"
                      className="w-full font-bold"
                      onClick={() => handleResendVerification(verificationEmail || email)}
                      disabled={resendCooldown > 0 || isResending}
                      isLoading={isResending}
                    >
                      <Send className="h-4 w-4 mr-2" />
                      {resendCooldown > 0 ? `Resend Link in ${resendCooldown}s` : 'Send Fresh Verification Link'}
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="md"
                      className="w-full text-xs font-semibold"
                      onClick={() => handleTabSwitch('signin')}
                    >
                      Return to Sign In
                    </Button>
                  </div>
                </div>
              )}

              {(verifyStatus === 'invalid' || verifyStatus === 'error') && (
                <div className="space-y-4 py-2">
                  <div className="inline-flex h-16 w-16 items-center justify-center rounded-2xl bg-rose-50 dark:bg-rose-950/60 text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-800 shadow-md mx-auto">
                    <AlertCircle className="h-8 w-8" />
                  </div>
                  <div className="space-y-2">
                    <h3 className="text-xl font-bold text-slate-900 dark:text-white">
                      Invalid Verification Link
                    </h3>
                    <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                      {verifyMessage || 'This verification link is invalid, malformed, or has already been consumed.'}
                    </p>
                  </div>
                  <div className="space-y-3 pt-2">
                    <Button
                      type="button"
                      variant="primary"
                      size="md"
                      className="w-full font-bold"
                      onClick={() => handleTabSwitch('signin')}
                    >
                      Sign In to StudyOrbit
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="md"
                      className="w-full text-xs font-semibold"
                      onClick={() => {
                        setMode('check-inbox');
                      }}
                    >
                      Request New Verification Link
                    </Button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <>
              {/* Tabs */}
              <div className="flex rounded-xl p-1 bg-slate-100 dark:bg-slate-800/80 mb-6">
                <button
                  type="button"
                  onClick={() => handleTabSwitch('signin')}
                  className={`flex-1 py-2 rounded-lg text-xs font-bold transition-all ${
                    mode === 'signin'
                      ? 'bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm'
                      : 'text-slate-500 hover:text-slate-800 dark:hover:text-white'
                  }`}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => handleTabSwitch('signup')}
                  className={`flex-1 py-2 rounded-lg text-xs font-bold transition-all ${
                    mode === 'signup'
                      ? 'bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm'
                      : 'text-slate-500 hover:text-slate-800 dark:hover:text-white'
                  }`}
                >
                  Register
                </button>
              </div>

              {/* Inline Error Banner */}
              {errorMessage && (
                <div role="alert" className="mb-4 p-3 rounded-xl border border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-300 text-xs space-y-2 animate-in fade-in duration-200">
                  <div className="flex items-start gap-2.5">
                    <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                    <span>{errorMessage}</span>
                  </div>
                  {emailVerificationRequired && isUnverifiedError && (
                    <div className="pt-1">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="w-full text-xs font-bold border-rose-400/40 text-rose-700 dark:text-rose-200 hover:bg-rose-500/20"
                        onClick={() => handleResendVerification(email)}
                        disabled={resendCooldown > 0 || isResending}
                        isLoading={isResending}
                      >
                        <RefreshCw className={`h-3.5 w-3.5 mr-1.5 ${isResending ? 'animate-spin' : ''}`} />
                        {resendCooldown > 0 ? `Resend Link in ${resendCooldown}s` : 'Resend Verification Link'}
                      </Button>
                    </div>
                  )}
                </div>
              )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'signup' && (
              <>
                <Input
                  label="Full Name *"
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  leftIcon={<User className="h-4 w-4" />}
                  placeholder="e.g. Sudip Kumar Yadav"
                />
                <Input
                  label="Degree Program / Major *"
                  type="text"
                  required
                  value={course}
                  onChange={(e) => setCourse(e.target.value)}
                  leftIcon={<GraduationCap className="h-4 w-4" />}
                  placeholder="e.g. B.Tech Computer Science & Engineering"
                />
                <Input
                  label="University / Institution"
                  type="text"
                  value={university}
                  onChange={(e) => setUniversity(e.target.value)}
                  placeholder="e.g. Tribhuvan University / IOE"
                />
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                      Semester
                    </label>
                    <select
                      value={semester}
                      onChange={(e) => setSemester(e.target.value)}
                      className="w-full text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-2.5 text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    >
                      <option value="1st Semester">1st Semester</option>
                      <option value="2nd Semester">2nd Semester</option>
                      <option value="3rd Semester">3rd Semester</option>
                      <option value="4th Semester">4th Semester</option>
                      <option value="5th Semester">5th Semester</option>
                      <option value="6th Semester">6th Semester</option>
                      <option value="7th Semester">7th Semester</option>
                      <option value="8th Semester">8th Semester</option>
                    </select>
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                      Academic Year
                    </label>
                    <select
                      value={academicYear}
                      onChange={(e) => setAcademicYear(e.target.value)}
                      className="w-full text-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-2.5 text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    >
                      <option value="1st Year">1st Year</option>
                      <option value="2nd Year">2nd Year</option>
                      <option value="3rd Year">3rd Year</option>
                      <option value="Final Year">Final Year</option>
                      <option value="Graduate">Graduate</option>
                    </select>
                  </div>
                </div>
              </>
            )}

            <Input
              label="Academic Email Address *"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              leftIcon={<Mail className="h-4 w-4" />}
              placeholder="e.g. sudip.yadav@university.edu"
            />

            <div className="relative">
              <Input
                label="Password *"
                type={showPassword ? 'text' : 'password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                leftIcon={<Lock className="h-4 w-4" />}
                placeholder="Enter password (min 8 characters)"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-[34px] text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>

            {mode === 'signup' && (
              <div className="relative">
                <Input
                  label="Confirm Password *"
                  type={showConfirmPassword ? 'text' : 'password'}
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  leftIcon={<Lock className="h-4 w-4" />}
                  placeholder="Repeat your password"
                />
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                  className="absolute right-3 top-[34px] text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors"
                  aria-label={showConfirmPassword ? 'Hide password' : 'Show password'}
                >
                  {showConfirmPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            )}

            {mode === 'signin' && (
              <div className="flex items-center justify-between text-xs pt-1">
                <span className="text-slate-500">Need help signing in?</span>
                <button
                  type="button"
                  onClick={() => {
                    setResetEmail(email);
                    setShowResetModal(true);
                  }}
                  className="text-indigo-600 dark:text-indigo-400 hover:underline font-semibold"
                >
                  Forgot password?
                </button>
              </div>
            )}

            {mode === 'signup' && (
              <div className="flex items-start gap-2 pt-1">
                <input
                  type="checkbox"
                  id="terms"
                  checked={acceptTerms}
                  onChange={(e) => setAcceptTerms(e.target.checked)}
                  className="mt-0.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                <label htmlFor="terms" className="text-xs text-slate-500 dark:text-slate-400">
                  I agree to the academic planning Terms of Service and Privacy Policy. Default role is strictly verified as Student.
                </label>
              </div>
            )}

            <Button
              type="submit"
              variant="primary"
              size="lg"
              className="w-full mt-2 font-bold shadow-lg shadow-indigo-500/25"
              isLoading={isLoading}
            >
              {mode === 'signin' ? 'Sign In to Account' : 'Register Student Account'}
              <ArrowRight className="h-4 w-4 ml-2" />
            </Button>
          </form>

          {/* Toggle between Sign In / Register */}
          <div className="mt-6 pt-4 border-t border-slate-200 dark:border-slate-800 text-center text-xs text-slate-500">
            {mode === 'signin' ? (
              <p>
                Don&apos;t have an account yet?{' '}
                <button
                  type="button"
                  onClick={() => handleTabSwitch('signup')}
                  className="text-indigo-600 dark:text-indigo-400 font-bold hover:underline"
                >
                  Create Student Account
                </button>
              </p>
            ) : (
              <p>
                Already have {emailVerificationRequired ? 'a verified' : 'an'} account?{' '}
                <button
                  type="button"
                  onClick={() => handleTabSwitch('signin')}
                  className="text-indigo-600 dark:text-indigo-400 font-bold hover:underline"
                >
                  Sign In
                </button>
              </p>
            )}
          </div>
        </>
      )}
    </Card>
  </div>

      {/* Password Reset Modal */}
      <Modal
        isOpen={showResetModal}
        onClose={() => {
          setShowResetModal(false);
          setIsResetStepToken(false);
          setResetModalError(null);
        }}
        title={isResetStepToken ? 'Set New Password' : 'Reset Student Password'}
        description={
          isResetStepToken
            ? 'Enter the 15-minute token dispatched to your email'
            : 'We will send secure recovery instructions'
        }
        maxWidth="md"
      >
        <div className="space-y-4">
          {resetModalError && (
            <div role="alert" className="p-3 rounded-xl border border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-300 text-xs flex items-start gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{resetModalError}</span>
            </div>
          )}

              {!passwordResetEnabled ? (
                <div className="space-y-4 py-2">
                  <div className="p-4 rounded-xl border border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-200 text-xs space-y-2">
                    <div className="flex items-center gap-2 font-bold text-sm text-amber-700 dark:text-amber-300">
                      <AlertCircle className="h-4 w-4 shrink-0" />
                      <span>Password Reset Temporarily Unavailable</span>
                    </div>
                    <p className="leading-relaxed">
                      Email delivery is temporarily disabled for local development while SMTP configuration is pending.
                    </p>
                    <p className="leading-relaxed text-[11px] text-amber-700/80 dark:text-amber-300/80">
                      To update your password or administrator credentials, please run the administrative CLI utility:
                    </p>
                    <code className="block p-2 rounded bg-black/10 dark:bg-black/30 font-mono text-[11px] text-slate-800 dark:text-slate-200">
                      python -m app.scripts.create_admin
                    </code>
                  </div>
                  <div className="flex justify-end pt-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setShowResetModal(false)}
                    >
                      Close
                    </Button>
                  </div>
                </div>
              ) : !isResetStepToken ? (
                <form onSubmit={handleRequestPasswordReset} className="space-y-4">
                  <Input
                    label="Registered Academic Email *"
                    type="email"
                    required
                    value={resetEmail}
                    onChange={(e) => setResetEmail(e.target.value)}
                    leftIcon={<Mail className="h-4 w-4" />}
                    placeholder="student@university.edu"
                  />
                  <div className="flex justify-end gap-2 pt-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setShowResetModal(false)}
                    >
                      Cancel
                    </Button>
                    <Button
                      type="submit"
                      variant="primary"
                      size="sm"
                      isLoading={isResetting}
                      className="font-bold"
                    >
                      Send Reset Instructions
                    </Button>
                  </div>
                </form>
              ) : (
                <form onSubmit={handleConfirmPasswordReset} className="space-y-4">
                  <Input
                    label="Reset Token *"
                    type="text"
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    placeholder="Paste the 64-character token"
                  />
                  <Input
                    label="New Secure Password *"
                    type="password"
                    required
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Min 8 characters"
                  />
                  <Input
                    label="Confirm New Password *"
                    type="password"
                    required
                    value={confirmNewPassword}
                    onChange={(e) => setConfirmNewPassword(e.target.value)}
                    placeholder="Re-enter new password"
                  />
                  <div className="flex justify-between items-center pt-2">
                    <button
                      type="button"
                      onClick={() => setIsResetStepToken(false)}
                      className="text-xs text-indigo-500 hover:underline"
                    >
                      Back to email
                    </button>
                    <Button
                      type="submit"
                      variant="primary"
                      size="sm"
                      isLoading={isResetting}
                      className="font-bold"
                    >
                      Update Password
                    </Button>
                  </div>
                </form>
              )}
            </div>
      </Modal>
    </div>
  );
};
