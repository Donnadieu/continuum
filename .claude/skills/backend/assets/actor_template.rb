# frozen_string_literal: true

# ServiceActor template for Andela business logic
#
# Usage:
# 1. Replace ResourceAction with your actor name (e.g., CreateUser, AuthenticateUser)
# 2. Define inputs with types and validations
# 3. Define outputs
# 4. Implement call method
# 5. Use fail!(error:) for failures
#
# File location: app/actors/resource_action.rb

class ResourceAction < Actor
  # Fail on argument errors (missing required inputs)
  fail_on ServiceActor::ArgumentError

  # === INPUT DECLARATIONS ===

  # Required input with type
  input :email, type: String, allow_nil: false

  # Required input with custom validation
  input :password, type: String, allow_nil: false

  # Optional input with default
  input :remember_me, type: [TrueClass, FalseClass], default: false

  # Hash input
  input :attributes, type: Hash, default: -> { {} }

  # Model input
  input :user, type: User, allow_nil: true

  # Input with custom validation
  input :role, type: String, in: %w[admin staff client], default: 'client'

  # === OUTPUT DECLARATIONS ===

  output :resource
  output :token

  # === MAIN LOGIC ===

  def call
    validate_inputs
    perform_action
    generate_token
  end

  private

  def validate_inputs
    fail!(error: 'Email is required') if email.blank?
    fail!(error: 'Invalid email format') unless email.match?(URI::MailTo::EMAIL_REGEXP)
  end

  def perform_action
    self.resource = Resource.create!(
      email: email,
      role: role
    )
  rescue ActiveRecord::RecordInvalid => e
    fail!(error: e.record.errors.full_messages.join(', '))
  end

  def generate_token
    self.token = JsonWebToken.encode(user_id: resource.id)
  end
end

# === COMPOSITE ACTOR EXAMPLE ===
#
# Use `play` for multi-step workflows:
#
# class SignUpUser < Actor
#   input :user_attributes, type: Hash, allow_nil: false
#   output :user
#
#   # Chain of actors to execute in order
#   play ValidateUserAttributes,
#        CreateUser,
#        SendWelcomeEmail
#
#   # Conditional actor
#   play :notify_admin, if: ->(actor) { actor.user.admin? }
#
#   private
#
#   def notify_admin
#     AdminMailer.new_admin_user(user: user).deliver_later
#   end
# end

# === MEMOIZATION EXAMPLE ===
#
# Use memoize for expensive operations:
#
# class ProcessData < Actor
#   input :data_id, type: Integer
#
#   def call
#     process(fetched_data)
#   end
#
#   private
#
#   def fetched_data
#     ExternalApi.fetch(data_id)
#   end
#   memoize :fetched_data
# end

# === USAGE EXAMPLES ===
#
# # Using .result (returns result object, doesn't raise on failure)
# result = ResourceAction.result(email: 'user@example.com', password: 'secret')
#
# if result.success?
#   puts result.resource.id
#   puts result.token
# else
#   puts result.error  # Error message from fail!
# end
#
# # Using .call (raises ServiceActor::Failure on failure)
# begin
#   result = ResourceAction.call(email: 'user@example.com', password: 'secret')
#   puts result.resource.id
# rescue ServiceActor::Failure => e
#   puts e.result.error
# end
#
# # In Grape endpoint:
# result = ResourceAction.result(params.slice(:email, :password))
# if result.success?
#   created(result.resource)
# else
#   validation_error!(result.error)
# end

# === FAILURE PATTERNS ===
#
# IMPORTANT: Always use `error:` (singular) not `errors:`
#
# Simple error message:
#   fail!(error: 'Something went wrong')
#
# With error hash (for form validation):
#   fail!(error: { email: 'is invalid', password: 'is too short' })
#
# From ActiveRecord validation:
#   fail!(error: record.errors.full_messages.join(', '))
