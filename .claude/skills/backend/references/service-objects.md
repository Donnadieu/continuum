# ServiceActor Patterns for Andela

Service actors are Ruby classes that encapsulate complex business logic using
the `service_actor` gem. They keep API endpoints thin and models focused on data
persistence.

## When to Use Actors

Create an actor when:

- Operation involves multiple models
- Business logic is complex (more than 5-10 lines)
- Operation has multiple steps that should be atomic
- Logic doesn't naturally belong in a model
- You need to interact with external APIs
- Operation requires specific error handling
- Same logic is used in multiple places

**Don't use for:**

- Simple CRUD operations
- Single-line operations
- Pure model behavior (belongs in the model)

## Basic Actor Structure

All actors inherit from `Actor` (from the `service_actor` gem):

```ruby
class AuthenticateUser < Actor
  fail_on ServiceActor::ArgumentError

  input :email, type: String, allow_nil: false
  input :password, type: String, allow_nil: false

  output :user
  output :token

  def call
    self.user = User.find_by_credentials(email, password)
    fail!(error: 'Wrong email or password') unless user

    self.token = generate_token
  end

  private

  def generate_token
    JsonWebToken.encode(user_id: user.id)
  end
end
```

## Input Declarations

### Required Inputs

```ruby
input :email, type: String, allow_nil: false
input :user, type: User
input :attributes, type: Hash
```

### Optional Inputs with Defaults

```ruby
input :notify, type: [TrueClass, FalseClass], default: true
input :options, type: Hash, default: -> { {} }
```

### Input Validation

```ruby
# Enum validation
input :role, type: String, in: %w[admin staff client]

# Custom validation in call method
def call
  unless email.match?(URI::MailTo::EMAIL_REGEXP)
    fail!(error: 'Invalid email format')
  end
end
```

## Output Declarations

```ruby
output :user
output :token
output :message

def call
  self.user = create_user
  self.token = generate_token
  self.message = 'User created successfully'
end
```

## Failure Handling

### IMPORTANT: Use `error:` not `errors:`

```ruby
# CORRECT - use singular error:
fail!(error: 'Something went wrong')
fail!(error: { email: 'is invalid', password: 'is too short' })

# WRONG - deprecated, will cause warnings
fail!(errors: { email: 'is invalid' }) # DON'T USE
```

### Common Failure Patterns

```ruby
# Simple error message
fail!(error: 'User not found')

# From ActiveRecord validation
rescue ActiveRecord::RecordInvalid => e
  fail!(error: e.record.errors.full_messages.join(', '))

# Hash of field errors
fail!(error: { email: 'is already taken' })
```

## Composite Actors with `play`

Chain multiple actors together:

```ruby
class SignUpClient < Actor
  input :user_attributes, type: Hash, allow_nil: false
  output :user

  # Execute these actors in order
  play BuildOrganizationForClientUser, CreateClientUser, SendMagicLink

  # Conditional actor
  play :send_ofac_notification, if: ->(actor) { actor.user.ofac_flagged? }

  private

  def send_ofac_notification
    VerificationMailer.unable_to_signup_email(user: user).deliver_now
  end
end
```

### How `play` Works

- Actors share inputs/outputs through the result object
- If any actor fails, the chain stops
- Private methods can be used as actor steps

## Memoization

Use `memoize` for expensive operations:

```ruby
class ProcessExternalData < Actor
  input :data_id, type: Integer
  output :result

  def call
    self.result = process(external_data)
  end

  private

  def external_data
    ExternalApi.fetch(data_id) # Only called once
  end
  memoize :external_data
end
```

## Using Actors

### In Grape Endpoints

```ruby
post do
  result =
    AuthenticateUser.result(email: params[:email], password: params[:password])

  if result.success?
    ok(token: result.token)
  else
    authentication_error!(result.error)
  end
end
```

### With .result vs .call

```ruby
# .result - Returns result object, never raises
result = MyActor.result(input: value)
result.success? ? result.output_name : result.error

# .call - Raises ServiceActor::Failure on failure
begin
  result = MyActor.call(input: value)
  result.output_name
rescue ServiceActor::Failure => e
  e.result.error
end
```

## Real Example: CreateStaffUser

```ruby
class CreateStaffUser < Actor
  fail_on ServiceActor::ArgumentError

  input :email, type: String, allow_nil: false
  input :first_name, type: String, allow_nil: false
  input :last_name, type: String, allow_nil: false
  input :role_name, type: String, in: %w[admin staff], allow_nil: false
  input :created_by, type: User, allow_nil: false

  output :user

  def call
    validate_creator_permissions
    create_user
    send_setup_email
  end

  private

  def validate_creator_permissions
    return if created_by.role?(:admin)

    fail!(error: 'Only admins can create staff users')
  end

  def create_user
    self.user =
      User.create!(
        email: email,
        first_name: first_name,
        last_name: last_name,
        role: Role.find_by!(name: role_name),
        password: SecureRandom.hex(16)
      )
  rescue ActiveRecord::RecordInvalid => e
    fail!(error: e.record.errors.full_messages.join(', '))
  end

  def send_setup_email
    UserMailer.account_setup(user: user).deliver_later
  end
end
```

## Testing Actors

### Unit Test Pattern

```ruby
RSpec.describe AuthenticateUser do
  let(:email) { 'user@example.com' }
  let(:password) { 'password123' }
  let!(:user) { create(:user, email: email, password: password) }

  describe '.result' do
    context 'with valid credentials' do
      it 'returns successful result with user' do
        result = described_class.result(email: email, password: password)

        expect(result).to be_success
        expect(result.user).to eq(user)
      end
    end

    context 'with invalid credentials' do
      it 'returns failure with error message' do
        result =
          described_class.result(email: 'wrong@example.com', password: password)

        expect(result).to be_failure
        expect(result.error).to eq('Wrong email or password')
      end
    end
  end

  describe '.call' do
    it 'raises ServiceActor::Failure on invalid credentials' do
      expect do
        described_class.call(email: 'wrong@example.com', password: password)
      end.to raise_error(ServiceActor::Failure)
    end
  end
end
```

### Mocking Actor Results

```ruby
def mock_successful_actor_result(**outputs)
  double(ServiceActor::Result, success?: true, failure?: false, **outputs)
end

def mock_failed_actor_result(error_message)
  double(
    ServiceActor::Result,
    success?: false,
    failure?: true,
    error: error_message
  )
end

# Usage
allow(AuthenticateUser).to receive(:result).and_return(
  mock_successful_actor_result(user: user, token: 'jwt')
)
```

## File Organization

```
app/actors/
├── authenticate_user.rb
├── sign_up_client.rb
├── create_staff_user.rb
├── build_organization_for_client_user.rb
├── create_client_user.rb
└── send_magic_link.rb
```

## Best Practices

1. **Single Responsibility**: Each actor does one thing well
2. **Use `play` for workflows**: Chain related operations
3. **Always use `error:`**: Never use deprecated `errors:`
4. **Memoize expensive operations**: Especially external API calls
5. **Test both `.result` and `.call`**: Cover success and failure paths
6. **Keep actors thin**: Extract complex logic to private methods
7. **Use meaningful output names**: `output :user` not `output :result`

## Anti-Patterns to Avoid

### ❌ God Actor

```ruby
# DON'T: Actor doing too much
class ProcessMatter < Actor
  def call
    validate_matter
    create_tasks
    generate_documents
    send_emails
    update_analytics
    # ... 500 more lines
  end
end
```

**Better:** Use `play` to compose multiple actors.

### ❌ Using `errors:` instead of `error:`

```ruby
# DON'T: Deprecated syntax
fail!(errors: { email: 'is invalid' })

# DO: Use error:
fail!(error: { email: 'is invalid' })
```

### ❌ Swallowing Errors

```ruby
# DON'T: Hide errors
def call
  process_data
rescue StandardError
  fail!(error: 'Something went wrong') # Lost context
end

# DO: Preserve error details
def call
  process_data
rescue StandardError => e
  fail!(error: "Processing failed: #{e.message}")
end
```

## Summary

Actors are the primary pattern for business logic in Andela:

- Use `input` and `output` declarations
- Use `fail!(error:)` for failures (never `errors:`)
- Use `play` for multi-step workflows
- Use `memoize` for expensive operations
- Test with `.result` for success/failure checking
