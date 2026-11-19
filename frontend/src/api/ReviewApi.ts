import type {
  Account,
  ApproveRequest,
  Camera,
  Case,
  CaseEvent,
  CasePage,
  CaseStatus,
  Decision,
  DecisionPage,
  DecisionRequest,
  FineRule,
  OwnerLookup,
  PlateRequest,
  RejectRequest,
  Segment,
  SegmentDetail,
  SegmentPage,
  SegmentState,
  Stats,
  ViolationType,
} from './types'

/** An answer other than success: the HTTP status and the API's `detail`. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
  }
}

export interface PageParams {
  page?: number
  page_size?: number
}

export interface SegmentFilters extends PageParams {
  camera_id?: string
  state?: SegmentState
}

export interface CaseFilters extends PageParams {
  status?: CaseStatus
  violation_type?: ViolationType
  camera_id?: string
  /** First day, inclusive, YYYY-MM-DD in +07:00. */
  date_from?: string
  /** Last day, inclusive, YYYY-MM-DD in +07:00. */
  date_to?: string
  /** Part of a plate, confirmed or read by the OCR. */
  q?: string
}

export interface SegmentUpload {
  video: File
  camera_id: string
  /** ISO 8601 with its time zone: the time of the first frame. */
  recorded_at: string
}

/**
 * Everything the web app asks of the review API (review/contract/openapi.yaml), one method per operation.
 * The static interface uses an in-memory implementation; the HTTP one replaces it route by route.
 */
export interface ReviewApi {
  login(username: string, password: string): Promise<Account>
  logout(): Promise<void>
  me(): Promise<Account>
  cameras(): Promise<Camera[]>
  segments(filters?: SegmentFilters): Promise<SegmentPage>
  segment(id: number): Promise<SegmentDetail>
  segmentVideoUrl(id: number): string
  uploadSegment(upload: SegmentUpload, onProgress?: (fraction: number) => void): Promise<Segment>
  cases(filters?: CaseFilters): Promise<CasePage>
  getCase(id: number): Promise<Case>
  approve(id: number, body: ApproveRequest): Promise<Case>
  reject(id: number, body: RejectRequest): Promise<Case>
  correctPlate(id: number, body: PlateRequest): Promise<Case>
  owner(id: number): Promise<OwnerLookup>
  caseEvents(id: number): Promise<CaseEvent[]>
  fineRules(): Promise<FineRule[]>
  issueDecision(caseId: number, body: DecisionRequest): Promise<Decision>
  decisions(params?: PageParams): Promise<DecisionPage>
  decision(id: number): Promise<Decision>
  stats(): Promise<Stats>
}
