# Schéma de la base de données

Généré à partir des modèles Django.

```mermaid
erDiagram
  Institution {
    BigAutoField id
    CharField name
    CharField type
    CharField country
    ForeignKey parent
    DateTimeField created_at
  }
  UserProfile {
    BigAutoField id
    OneToOneField user
    ForeignKey institution
    BooleanField is_external
    CharField phone
    DateTimeField created_at
    DateTimeField updated_at
  }
  Event {
    BigAutoField id
    CharField title
    SlugField slug
    CharField event_type
    ForeignKey organizer
    ForeignKey institution
    TextField description
    TextField objectives
    CharField location
    DateTimeField start_date
    DateTimeField end_date
    DecimalField estimated_budget
    DecimalField approved_budget
    CharField budget_code
    CharField status
    DateTimeField submission_start
    DateTimeField submission_deadline
    DateTimeField review_deadline
    DateTimeField notification_date
    TextField submission_instructions
    PositiveIntegerField reviewers_per_paper
    JSONField review_criteria
    DateTimeField submitted_at
    DateTimeField published_at
    DateTimeField created_at
    DateTimeField updated_at
  }
  Validation {
    BigAutoField id
    ForeignKey event
    ForeignKey validator
    CharField level
    CharField decision
    TextField comment
    TextField allocated_resources
    DecimalField allocated_budget
    CharField budget_code
    DateTimeField created_at
  }
  CommitteeMember {
    BigAutoField id
    ForeignKey event
    ForeignKey user
    ForeignKey affiliation
    CharField role
    TextField expertise
    CharField invitation_status
    DateTimeField invited_at
    DateTimeField accepted_at
  }
  Theme {
    BigAutoField id
    ForeignKey event
    CharField name
    TextField description
  }
  ExternalInvitation {
    BigAutoField id
    ForeignKey event
    ForeignKey invited_by
    CharField first_name
    CharField last_name
    CharField email
    CharField institution_name
    CharField country
    TextField expertise
    CharField role
    UUIDField token
    CharField status
    DateTimeField created_at
    DateTimeField expires_at
    DateTimeField responded_at
    ForeignKey user
  }
  EventTypeRule {
    BigAutoField id
    CharField code
    CharField scope
    PositiveIntegerField min_days
    BooleanField reaches_rectorate
    BooleanField is_active
  }
  Submission {
    BigAutoField id
    CharField language
    CharField preferred_format
    CharField accepted_format
    BooleanField is_withdrawn
    DateTimeField withdrawn_at
    TextField withdrawal_reason
    UUIDField reference
    ForeignKey event
    ForeignKey theme
    ForeignKey submitted_by
    CharField title
    TextField abstract
    TextField keywords
    FileField original_file
    FileField anonymous_file
    PositiveIntegerField version
    CharField status
    CharField decision
    ForeignKey decided_by
    DateTimeField decided_at
    DateTimeField submitted_at
    DateTimeField updated_at
  }
  SubmissionAuthor {
    BigAutoField id
    ForeignKey submission
    CharField full_name
    CharField email
    ForeignKey institution
    PositiveIntegerField author_order
  }
  ReviewAssignment {
    BigAutoField id
    TextField conflict_reason
    DateTimeField conflict_declared_at
    ForeignKey submission
    ForeignKey reviewer
    CharField status
    DateTimeField assigned_at
    DateTimeField deadline
    DateTimeField last_reminder_at
  }
  Review {
    BigAutoField id
    CharField recommendation
    OneToOneField assignment
    JSONField scores
    DecimalField global_score
    TextField author_comment
    TextField confidential_comment
    DateTimeField submitted_at
    DateTimeField updated_at
  }
  ProgramSettings {
    BigAutoField id
    OneToOneField event
    DateTimeField author_registration_deadline
    BooleanField is_published
    DateTimeField published_at
    DateTimeField updated_at
  }
  ScientificSession {
    BigAutoField id
    ForeignKey event
    ForeignKey theme
    CharField title
    CharField session_type
    CharField mode
    DateTimeField start_at
    DateTimeField end_at
    CharField room
    CharField meeting_url
    CharField chair_name
    ForeignKey chair
    TextField description
    BooleanField is_completed
    DateTimeField created_at
    DateTimeField updated_at
  }
  SessionCommunication {
    BigAutoField id
    ForeignKey session
    OneToOneField submission
    ForeignKey presenter
    CharField presentation_mode
    PositiveIntegerField position
    PositiveIntegerField duration_minutes
    DateTimeField created_at
  }
  ScientificGuest {
    BigAutoField id
    ForeignKey event
    ForeignKey session
    CharField full_name
    CharField email
    CharField affiliation
    CharField talk_title
    TextField biography
    BooleanField is_remote
    OneToOneField registration
    DateTimeField created_at
  }
  RegistrationCategory {
    BigAutoField id
    ForeignKey event
    CharField name
    DecimalField price
    TextField description
    BooleanField is_active
  }
  Registration {
    BigAutoField id
    CharField attendance_mode
    DateTimeField consent_at
    UUIDField reference
    ForeignKey event
    ForeignKey user
    CharField full_name
    CharField email
    ForeignKey institution
    ForeignKey category
    DecimalField amount
    CharField payment_status
    DateTimeField created_at
    DateTimeField updated_at
  }
  Payment {
    BigAutoField id
    ForeignKey registration
    UUIDField transaction_ref
    UUIDField idempotency_key
    DecimalField amount
    CharField status
    TextField failure_reason
    DateTimeField created_at
    DateTimeField confirmed_at
  }
  Cancellation {
    BigAutoField id
    OneToOneField registration
    DateTimeField cancelled_at
    BooleanField was_paid
    DecimalField refund_amount
  }
  Lodging {
    BigAutoField id
    ForeignKey event
    CharField name
    CharField description
    PositiveIntegerField places
  }
  LodgingBooking {
    BigAutoField id
    OneToOneField registration
    ForeignKey lodging
    DateTimeField created_at
  }
  ArchiveDeposit {
    BigAutoField id
    ForeignKey event
    CharField target
    CharField reference
    CharField doi
    CharField checksum
    PositiveIntegerField items
    ForeignKey deposited_by
    DateTimeField deposited_at
  }
  EventATS {
    BigAutoField id
    ForeignKey event
    ForeignKey user
    DateTimeField created_at
  }
  EventCapacity {
    BigAutoField id
    OneToOneField event
    PositiveIntegerField onsite_capacity
  }
  Attendance {
    BigAutoField id
    OneToOneField registration
    ForeignKey checked_by
    DateTimeField checked_at
  }
  Document {
    BigAutoField id
    ForeignKey registration
    CharField document_type
    UUIDField verification_code
    DateTimeField generated_at
    BooleanField is_revoked
  }
  Attestation {
    BigAutoField id
    CharField kind
    ForeignKey event
    CharField email
    CharField full_name
    ForeignKey submission
    UUIDField verification_code
    DateTimeField generated_at
    BooleanField is_revoked
  }
  Notification {
    BigAutoField id
    ForeignKey user
    ForeignKey event
    CharField type
    CharField title
    TextField message
    BooleanField is_read
    DateTimeField read_at
    DateTimeField created_at
  }
  AuditLog {
    BigAutoField id
    ForeignKey actor
    ForeignKey event
    CharField action
    CharField target_type
    CharField target_id
    JSONField details
    DateTimeField created_at
  }
  Institution ||--o{ Institution : parent
  User ||--o| UserProfile : user
  Institution ||--o{ UserProfile : institution
  User ||--o{ Event : organizer
  Institution ||--o{ Event : institution
  Event ||--o{ Validation : event
  User ||--o{ Validation : validator
  Event ||--o{ CommitteeMember : event
  User ||--o{ CommitteeMember : user
  Institution ||--o{ CommitteeMember : affiliation
  Event ||--o{ Theme : event
  Event ||--o{ ExternalInvitation : event
  User ||--o{ ExternalInvitation : invited_by
  User ||--o{ ExternalInvitation : user
  Event ||--o{ Submission : event
  Theme ||--o{ Submission : theme
  User ||--o{ Submission : submitted_by
  User ||--o{ Submission : decided_by
  Submission ||--o{ SubmissionAuthor : submission
  Institution ||--o{ SubmissionAuthor : institution
  Submission ||--o{ ReviewAssignment : submission
  CommitteeMember ||--o{ ReviewAssignment : reviewer
  ReviewAssignment ||--o| Review : assignment
  Event ||--o| ProgramSettings : event
  Event ||--o{ ScientificSession : event
  Theme ||--o{ ScientificSession : theme
  User ||--o{ ScientificSession : chair
  ScientificSession ||--o{ SessionCommunication : session
  Submission ||--o| SessionCommunication : submission
  SubmissionAuthor ||--o{ SessionCommunication : presenter
  Event ||--o{ ScientificGuest : event
  ScientificSession ||--o{ ScientificGuest : session
  Registration ||--o| ScientificGuest : registration
  Event ||--o{ RegistrationCategory : event
  Event ||--o{ Registration : event
  Registration ||--o| Cancellation : registration
  Event ||--o{ Lodging : event
  Lodging ||--o{ LodgingBooking : lodging
  Registration ||--o| LodgingBooking : registration
  Event ||--o{ ArchiveDeposit : event
  User ||--o{ Registration : user
  Institution ||--o{ Registration : institution
  RegistrationCategory ||--o{ Registration : category
  Registration ||--o{ Payment : registration
  Event ||--o{ EventATS : event
  User ||--o{ EventATS : user
  Event ||--o| EventCapacity : event
  Registration ||--o| Attendance : registration
  User ||--o{ Attendance : checked_by
  Registration ||--o{ Document : registration
  Event ||--o{ Attestation : event
  Submission ||--o{ Attestation : submission
  User ||--o{ Notification : user
  Event ||--o{ Notification : event
  User ||--o{ AuditLog : actor
  Event ||--o{ AuditLog : event
```
