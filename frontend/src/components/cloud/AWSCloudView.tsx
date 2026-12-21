import React, { useEffect, useState } from 'react';
import {
  Cloud,
  Database,
  Cpu,
  Bell,
  Zap,
  Globe,
  HardDrive,
  RefreshCw,
  ShieldCheck,
  Layers,
  CheckCircle2,
  AlertTriangle,
  Send,
  Loader2,
  Archive,
  Lock,
} from 'lucide-react';
import {
  cloudService,
  CloudOverview,
  LambdaAuditResult,
  S3ObjectInspection,
} from '../../services/cloud';
import { fileService } from '../../services/files';
import { FileItem } from '../../types';
import { useAuth } from '../../context/AuthContext';

export const AWSCloudView: React.FC = () => {
  const { user } = useAuth();
  const [overview, setOverview] = useState<CloudOverview | null>(null);
  const [files, setFiles] = useState<FileItem[]>([]);
  const [selectedFileId, setSelectedFileId] = useState<string>('');
  const [s3Object, setS3Object] = useState<S3ObjectInspection | null>(null);
  const [lambdaResult, setLambdaResult] = useState<LambdaAuditResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [inspecting, setInspecting] = useState(false);
  const [transitioning, setTransitioning] = useState<string | null>(null);
  const [auditing, setAuditing] = useState(false);

  // Admin Ops state
  const [snsEmail, setSnsEmail] = useState('');
  const [opsStatus, setOpsStatus] = useState<string | null>(null);
  const [opsLoading, setOpsLoading] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [ov, fl] = await Promise.all([
        cloudService.getOverview(),
        fileService.listFiles(),
      ]);
      setOverview(ov);
      setFiles(fl);
      if (fl.length > 0 && !selectedFileId) {
        setSelectedFileId(fl[0].id);
      }
    } catch (err) {
      console.error('Failed to load AWS cloud overview:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleInspectFile = async (fileId = selectedFileId) => {
    if (!fileId) return;
    setInspecting(true);
    setLambdaResult(null);
    try {
      const data = await cloudService.inspectS3Object(fileId);
      setS3Object(data);
    } catch (err: any) {
      setOpsStatus(err.response?.data?.detail || 'Failed to inspect S3 object.');
    } finally {
      setInspecting(false);
    }
  };

  useEffect(() => {
    if (selectedFileId) {
      handleInspectFile(selectedFileId);
    }
  }, [selectedFileId]);

  const handleTransitionTier = async (tier: 'STANDARD' | 'STANDARD_IA' | 'GLACIER_IR') => {
    if (!selectedFileId) return;
    setTransitioning(tier);
    setOpsStatus(null);
    try {
      const res = await cloudService.transitionStorageClass(selectedFileId, tier);
      setOpsStatus(`S3 object transitioned to ${res.new_storage_class} (${res.status}).`);
      await handleInspectFile(selectedFileId);
    } catch (err: any) {
      setOpsStatus(err.response?.data?.detail || 'Storage tier transition failed.');
    } finally {
      setTransitioning(null);
    }
  };

  const handleLambdaAudit = async () => {
    if (!selectedFileId) return;
    setAuditing(true);
    setOpsStatus(null);
    try {
      const res = await cloudService.invokeLambdaAudit(selectedFileId);
      setLambdaResult(res);
      await handleInspectFile(selectedFileId);
    } catch (err: any) {
      setOpsStatus(err.response?.data?.detail || 'AWS Lambda audit failed.');
    } finally {
      setAuditing(false);
    }
  };

  const handleSubscribeSns = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!snsEmail.trim()) return;
    setOpsLoading('sns_sub');
    setOpsStatus(null);
    try {
      const res = await cloudService.subscribeSns(snsEmail.trim());
      setOpsStatus(res.message);
      setSnsEmail('');
      await loadAll();
    } catch (err: any) {
      setOpsStatus(err.response?.data?.detail || 'SNS subscription failed.');
    } finally {
      setOpsLoading(null);
    }
  };

  const handleTestAlert = async () => {
    setOpsLoading('sns_test');
    setOpsStatus(null);
    try {
      const res = await cloudService.publishTestAlert();
      setOpsStatus(`Amazon SNS alert published (MessageId: ${res.message_id}).`);
    } catch (err: any) {
      setOpsStatus(err.response?.data?.detail || 'SNS alert test failed.');
    } finally {
      setOpsLoading(null);
    }
  };

  const handleInvalidateCdn = async () => {
    setOpsLoading('cf_inv');
    setOpsStatus(null);
    try {
      const res = await cloudService.invalidateCloudFront();
      setOpsStatus(`CloudFront cache invalidation created (${res.invalidation_id} — ${res.status}).`);
    } catch (err: any) {
      setOpsStatus(err.response?.data?.detail || 'CloudFront invalidation failed.');
    } finally {
      setOpsLoading(null);
    }
  };

  if (loading) {
    return (
      <div className="flex h-80 items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
      </div>
    );
  }

  const isLive = overview?.mode === 'aws_live';

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12 animate-fade-in">
      {/* ── Top Banner ── */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-amber-500 to-orange-600 text-white flex items-center justify-center shadow-lg shadow-orange-500/20">
            <Cloud className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-xl font-bold text-slate-900 dark:text-slate-100">
                AWS Cloud Control Plane & Serverless Ops
              </h1>
              <span
                className={`px-2.5 py-0.5 text-[11px] font-bold rounded-full border ${
                  isLive
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-400 dark:border-emerald-800'
                    : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/40 dark:text-amber-400 dark:border-amber-800'
                }`}
              >
                {isLive ? `LIVE AWS (${overview?.aws_region})` : 'LOCAL STANDBY'}
              </span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Direct-to-S3 Pre-signed Data Plane • FinOps Storage Class Tiering • Event-Driven AWS Lambda • CloudWatch & SNS
            </p>
          </div>
        </div>

        <button
          onClick={loadAll}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shadow-sm transition-colors self-start md:self-auto"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh AWS State
        </button>
      </div>

      {opsStatus && (
        <div className="p-3.5 rounded-xl bg-indigo-50 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800 text-xs font-medium text-indigo-800 dark:text-indigo-200 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{opsStatus}</span>
        </div>
      )}

      {/* ── Cloud Services Topology Cards ── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-3">
            <span className="p-2 rounded-xl bg-orange-50 dark:bg-orange-950/40 text-orange-600 dark:text-orange-400">
              <HardDrive className="w-4 h-4" />
            </span>
            <span className="text-[10px] font-bold uppercase text-slate-400">Object Storage</span>
          </div>
          <p className="text-sm font-bold text-slate-900 dark:text-slate-100 truncate">
            {overview?.s3.bucket || 'cloudvault-bucket'}
          </p>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Versioning: <strong>{overview?.s3.versioning}</strong> • SSE: <strong>AES-256</strong>
          </p>
          <p className="text-[11px] text-emerald-600 dark:text-emerald-400 mt-1">
            {overview?.s3.lifecycle_enabled ? '✓ Lifecycle IA/Glacier Active' : 'Pre-signed Direct Transfers Ready'}
          </p>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-3">
            <span className="p-2 rounded-xl bg-violet-50 dark:bg-violet-950/40 text-violet-600 dark:text-violet-400">
              <Globe className="w-4 h-4" />
            </span>
            <span className="text-[10px] font-bold uppercase text-slate-400">Edge CDN</span>
          </div>
          <p className="text-sm font-bold text-slate-900 dark:text-slate-100 truncate">
            {overview?.cloudfront.domain_name || 'CloudFront OAC Edge'}
          </p>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Status: <strong>{overview?.cloudfront.status}</strong>
          </p>
          <p className="text-[11px] text-slate-400 mt-1 truncate">
            ID: {overview?.cloudfront.distribution_id || 'Configured on AWS deploy'}
          </p>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-3">
            <span className="p-2 rounded-xl bg-amber-50 dark:bg-amber-950/40 text-amber-600 dark:text-amber-400">
              <Zap className="w-4 h-4" />
            </span>
            <span className="text-[10px] font-bold uppercase text-slate-400">Serverless</span>
          </div>
          <p className="text-sm font-bold text-slate-900 dark:text-slate-100 truncate">
            {overview?.lambda_function || 's3-event-processor'}
          </p>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            24h Invocations: <strong>{overview?.cloudwatch.lambda_invocations_24h ?? 0}</strong>
          </p>
          <p className="text-[11px] text-slate-400 mt-1">Auto-audits S3 ObjectCreated events</p>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-3">
            <span className="p-2 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400">
              <Cpu className="w-4 h-4" />
            </span>
            <span className="text-[10px] font-bold uppercase text-slate-400">CloudWatch</span>
          </div>
          <p className="text-sm font-bold text-slate-900 dark:text-slate-100">
            EC2 CPU: {overview?.cloudwatch.ec2_cpu_pct !== null && overview?.cloudwatch.ec2_cpu_pct !== undefined ? `${overview.cloudwatch.ec2_cpu_pct}%` : '—'}
          </p>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            RDS Free: <strong>{overview?.cloudwatch.rds_free_storage_gb ?? '—'} GB</strong> • Conns: <strong>{overview?.cloudwatch.rds_connections ?? '—'}</strong>
          </p>
          <p className="text-[11px] text-slate-400 mt-1">
            Active Alarms: {overview?.cloudwatch.alarms.length ?? 0}
          </p>
        </div>
      </div>

      {/* ── S3 Storage Class Tiering (FinOps) & Serverless Lambda Object Audit ── */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 shadow-sm space-y-5">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-slate-900 dark:text-slate-100 flex items-center gap-2">
              <Archive className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
              S3 FinOps Storage Class Tiering & Serverless Lambda Inspector
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Inspect live S3 object encryption, version history, and Lambda security tags, or archive cold files into Glacier Instant Retrieval.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={selectedFileId}
              onChange={(e) => setSelectedFileId(e.target.value)}
              className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-medium text-slate-800 dark:text-slate-100 max-w-xs"
            >
              {files.length === 0 ? (
                <option value="">No files uploaded yet</option>
              ) : (
                files.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} ({(f.size_bytes / 1024).toFixed(1)} KB)
                  </option>
                ))
              )}
            </select>
            <button
              onClick={() => handleInspectFile(selectedFileId)}
              disabled={!selectedFileId || inspecting}
              className="px-3.5 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200 disabled:opacity-50"
            >
              {inspecting ? 'Reading S3...' : 'Inspect'}
            </button>
          </div>
        </div>

        {s3Object && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 pt-2">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-700 dark:text-slate-200 flex items-center gap-1.5">
                  <Lock className="w-3.5 h-3.5 text-emerald-500" />
                  S3 Object Metadata
                </span>
                <span className="px-2 py-0.5 rounded-md bg-indigo-100 dark:bg-indigo-900/50 text-indigo-700 dark:text-indigo-300 text-[11px] font-bold">
                  {s3Object.storage_class}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 text-xs">
                <div>
                  <span className="text-slate-400 block text-[10px] uppercase">Encryption</span>
                  <span className="font-mono font-semibold text-slate-800 dark:text-slate-200">{s3Object.encryption}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px] uppercase">ETag</span>
                  <span className="font-mono font-semibold text-slate-800 dark:text-slate-200 truncate block">{s3Object.etag || '—'}</span>
                </div>
                <div className="col-span-2">
                  <span className="text-slate-400 block text-[10px] uppercase">S3 Key</span>
                  <span className="font-mono text-[11px] text-slate-600 dark:text-slate-300 break-all">{s3Object.storage_key}</span>
                </div>
              </div>

              {Object.keys(s3Object.tags).length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {Object.entries(s3Object.tags).map(([k, v]) => (
                    <span
                      key={k}
                      className="px-2 py-0.5 rounded-md bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-[10px] font-mono text-emerald-700 dark:text-emerald-300"
                    >
                      {k}={v}
                    </span>
                  ))}
                </div>
              )}

              <div className="pt-2 border-t border-slate-200 dark:border-slate-700 flex flex-wrap gap-2">
                {(['STANDARD', 'STANDARD_IA', 'GLACIER_IR'] as const).map((tier) => (
                  <button
                    key={tier}
                    onClick={() => handleTransitionTier(tier)}
                    disabled={transitioning !== null || !isLive || s3Object.storage_class === tier}
                    className="px-3 py-1.5 rounded-lg text-[11px] font-bold border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 hover:border-indigo-500 text-slate-700 dark:text-slate-200 disabled:opacity-40 transition-colors"
                  >
                    {transitioning === tier ? 'Moving...' : `Move to ${tier}`}
                  </button>
                ))}
                <button
                  onClick={handleLambdaAudit}
                  disabled={auditing || !isLive || !overview?.lambda_function}
                  className="px-3 py-1.5 rounded-lg text-[11px] font-bold bg-amber-500 hover:bg-amber-600 text-white disabled:opacity-40 flex items-center gap-1.5 ml-auto"
                >
                  <Zap className="w-3.5 h-3.5" />
                  {auditing ? 'Running Lambda...' : 'Run Lambda Audit'}
                </button>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800 space-y-3">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-200 flex items-center gap-1.5">
                <Layers className="w-3.5 h-3.5 text-indigo-500" />
                S3 Bucket Object Versions ({s3Object.versions.length})
              </span>

              {s3Object.versions.length === 0 ? (
                <p className="text-xs text-slate-400">
                  {isLive ? 'No version history returned.' : 'S3 object versioning metadata activates once deployed on AWS S3.'}
                </p>
              ) : (
                <div className="space-y-2 max-h-40 overflow-y-auto">
                  {s3Object.versions.map((v, i) => (
                    <div
                      key={v.version_id || i}
                      className="flex items-center justify-between text-[11px] p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800"
                    >
                      <span className="font-mono truncate max-w-[180px] text-slate-700 dark:text-slate-300">
                        {v.version_id}
                      </span>
                      <span className="text-slate-500">{v.storage_class}</span>
                      <span className="font-semibold text-emerald-600">
                        {v.is_latest ? 'LATEST' : 'ARCHIVE'}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {lambdaResult?.audit && (
                <div className="p-3 rounded-lg bg-slate-950 text-emerald-400 font-mono text-[11px] space-y-1">
                  <div className="font-bold text-amber-400">AWS Lambda Serverless Audit Response:</div>
                  <div>Risk Status: {lambdaResult.audit.risk_status} | SSE: {lambdaResult.audit.encryption}</div>
                  {lambdaResult.audit.sha256 && (
                    <div className="truncate">SHA-256: {lambdaResult.audit.sha256}</div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* ── CloudWatch Alarms, Amazon SNS & CloudFront Operations ── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-slate-100 flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-500" />
            Amazon CloudWatch Infrastructure Alarms
          </h3>
          {overview?.cloudwatch.alarms.length ? (
            <div className="space-y-2.5">
              {overview.cloudwatch.alarms.map((alarm) => (
                <div
                  key={alarm.name}
                  className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3"
                >
                  <div>
                    <p className="text-xs font-bold text-slate-800 dark:text-slate-200">{alarm.name}</p>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">{alarm.metric}</p>
                  </div>
                  <span
                    className={`px-2.5 py-0.5 text-[10px] font-bold rounded-full ${
                      alarm.state === 'OK'
                        ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400'
                        : 'bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-400'
                    }`}
                  >
                    {alarm.state}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/40 text-xs text-slate-500 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />
              <span>CloudWatch EC2 CPU & RDS Low-Storage alarms populate automatically once provisioned on AWS.</span>
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-slate-100 flex items-center gap-2">
            <Bell className="w-4 h-4 text-indigo-500" />
            Amazon SNS Alerts & CloudFront Edge Cache
          </h3>

          {user?.is_superuser ? (
            <>
              <form onSubmit={handleSubscribeSns} className="flex gap-2">
                <input
                  type="email"
                  required
                  value={snsEmail}
                  onChange={(e) => setSnsEmail(e.target.value)}
                  placeholder="Subscribe email for SNS security/CPU alerts..."
                  className="flex-1 px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs text-slate-900 dark:text-slate-100"
                />
                <button
                  type="submit"
                  disabled={opsLoading !== null || !overview?.sns.configured}
                  className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold disabled:opacity-40"
                >
                  Subscribe
                </button>
              </form>

              <div className="flex flex-wrap gap-2.5">
                <button
                  onClick={handleTestAlert}
                  disabled={opsLoading !== null || !overview?.sns.configured}
                  className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-white text-xs font-bold disabled:opacity-40"
                >
                  <Send className="w-3.5 h-3.5" />
                  Send Test SNS Alert
                </button>
                <button
                  onClick={handleInvalidateCdn}
                  disabled={opsLoading !== null || !overview?.cloudfront.configured}
                  className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-white text-xs font-bold disabled:opacity-40"
                >
                  <Database className="w-3.5 h-3.5" />
                  Invalidate CloudFront Cache (/*)
                </button>
              </div>
            </>
          ) : (
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Admin privileges required to modify SNS topic subscriptions or purge CloudFront edge caches.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
