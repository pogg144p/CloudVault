import api from './api';

export interface CloudWatchAlarm {
  name: string;
  state: string;
  metric?: string;
  reason?: string;
}

export interface SnsSubscription {
  protocol?: string;
  endpoint?: string;
  confirmed: boolean;
}

export interface CloudOverview {
  mode: 'aws_live' | 'local_standby';
  aws_region: string;
  s3: {
    bucket: string;
    region: string;
    driver: string;
    encryption: string;
    versioning: string;
    lifecycle_enabled: boolean;
    connected: boolean;
    error?: string;
  };
  cloudwatch: {
    available: boolean;
    ec2_cpu_pct: number | null;
    rds_connections: number | null;
    rds_free_storage_gb: number | null;
    lambda_invocations_24h: number | null;
    s3_bucket_bytes: number | null;
    s3_object_count: number | null;
    alarms: CloudWatchAlarm[];
    error?: string;
  };
  sns: {
    configured: boolean;
    topic_arn: string | null;
    subscriptions: SnsSubscription[];
    error?: string;
  };
  cloudfront: {
    configured: boolean;
    distribution_id: string | null;
    domain_name: string | null;
    status: string;
    error?: string;
  };
  lambda_function: string | null;
}

export interface S3ObjectVersion {
  version_id?: string | null;
  is_latest: boolean;
  size_bytes: number;
  storage_class: string;
  last_modified?: string | null;
}

export interface S3ObjectInspection {
  mode: 'aws_live' | 'local_standby';
  file_id: string;
  file_name: string;
  storage_key: string;
  storage_class: string;
  encryption: string;
  etag?: string | null;
  version_id?: string | null;
  last_modified?: string | null;
  tags: Record<string, string>;
  versions: S3ObjectVersion[];
}

export interface LambdaAuditResult {
  statusCode: number;
  mode: string;
  audit?: {
    bucket: string;
    key: string;
    size_bytes: number;
    encryption: string;
    storage_class: string;
    etag: string;
    version_id?: string | null;
    sha256?: string | null;
    risk_status: string;
  };
}

export const cloudService = {
  getOverview: async (): Promise<CloudOverview> => {
    const res = await api.get<CloudOverview>('/cloud/overview');
    return res.data;
  },

  inspectS3Object: async (fileId: string): Promise<S3ObjectInspection> => {
    const res = await api.get<S3ObjectInspection>(`/cloud/s3/object/${fileId}`);
    return res.data;
  },

  transitionStorageClass: async (
    fileId: string,
    storageClass: 'STANDARD' | 'STANDARD_IA' | 'GLACIER_IR'
  ): Promise<{ storage_key: string; new_storage_class: string; status: string }> => {
    const res = await api.post(`/cloud/s3/transition/${fileId}`, {
      storage_class: storageClass,
    });
    return res.data;
  },

  invokeLambdaAudit: async (fileId: string): Promise<LambdaAuditResult> => {
    const res = await api.post<LambdaAuditResult>(`/cloud/lambda/audit/${fileId}`);
    return res.data;
  },

  subscribeSns: async (email: string): Promise<{ message: string }> => {
    const res = await api.post('/cloud/sns/subscribe', { email });
    return res.data;
  },

  publishTestAlert: async (): Promise<{ message_id: string; status: string }> => {
    const res = await api.post('/cloud/sns/test-alert');
    return res.data;
  },

  invalidateCloudFront: async (): Promise<{ invalidation_id: string; status: string }> => {
    const res = await api.post('/cloud/cloudfront/invalidate');
    return res.data;
  },
};
