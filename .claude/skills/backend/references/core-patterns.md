# Andela Backend Architecture and Core Patterns

**Read this file when:** Understanding the overall architecture, getting started
with the codebase, or learning Andela-specific conventions

This document provides an overview of the Andela platform's backend
architecture, design patterns, and core domain models.

## System Overview

Andela is a B2B talent platform built with:

- **Backend**: Ruby on Rails with Grape API
- **Database**: PostgreSQL
- **Business Logic**: ServiceActor gem
- **Serialization**: Grape-Entity
- **Background Jobs**: ActiveJob
- **Testing**: RSpec

## Project Structure

```
backend/
├── app/
│   ├── actors/              # ServiceActor business logic
│   │   ├── authenticate_user.rb
│   │   ├── sign_up_client.rb
│   │   └── create_staff_user.rb
│   ├── api/                 # Grape API endpoints
│   │   ├── root.rb         # Main API class
│   │   ├── error_handlers.rb
│   │   ├── response_helpers.rb
│   │   ├── sessions/
│   │   └── clients/
│   ├── entities/            # Grape-Entity serializers
│   │   ├── application_entity.rb
│   │   └── user_entity.rb
│   ├── models/              # ActiveRecord models
│   ├── mailers/             # ActionMailer classes
│   └── jobs/                # ActiveJob background jobs
├── config/
├── db/
│   ├── migrate/
│   └── schema.rb
├── lib/
│   └── rubocop/            # Custom RuboCop cops
└── spec/
    ├── actors/             # Actor unit tests
    ├── api/                # API integration tests
    ├── models/             # Model specs
    └── factories/          # FactoryBot factories
```

## Architectural Patterns

### 1. ServiceActor for Business Logic

All complex business logic uses the ServiceActor gem. Actors are the primary
abstraction for operations that don't belong in models or API endpoints.

**When to use:**

- Multi-step operations
- Complex business logic
- Operations involving multiple models
- External API interactions
- Anything too complex for an API endpoint

**Location:** `app/actors/`

**Key patterns:**

```ruby
class AuthenticateUser < Actor
  fail_on ServiceActor::ArgumentError

  input :email, type: String, allow_nil: false
  input :password, type: String, allow_nil: false

  output :user

  def call
    self.user = User.find_by_credentials(email, password)
    fail!(error: 'Wrong email or password') unless user
  end
end
```

**Detailed documentation:** See `service-objects.md`

### 2. Grape API Framework

All API endpoints use Grape framework organized by resource.

**When to use:**

- Creating REST API endpoints
- Validating request parameters
- Returning JSON responses

**Location:** `app/api/`

**Key patterns:**

```ruby
module Api
  module Sessions
    class Create < Grape::API
      desc 'Login with email and password'

      params do
        requires :email, type: String
        requires :password, type: String
      end

      post do
        result =
          AuthenticateUser.result(
            email: params[:email],
            password: params[:password]
          )

        result.success? ? ok(result.user) : authentication_error!(result.error)
      end
    end
  end
end
```

**Detailed documentation:** See `api-development.md`

### 3. Grape-Entity Serialization

All JSON responses use Grape-Entity for consistent serialization.

**When to use:**

- Serializing models to JSON
- Defining API response structure
- Adding computed fields to responses

**Location:** `app/entities/`

**Key patterns:**

```ruby
class UserEntity < ApplicationEntity
  expose :id
  expose :email
  expose :first_name
  expose :last_name
  expose(:role) { |user| user.role.name }
end
```

### 4. Response Helpers

Standardized response methods for API endpoints.

**Location:** `app/api/response_helpers.rb`

**Key methods:**

```ruby
ok(payload) # 200 with auto-serialization
created(payload) # 201 with auto-serialization
no_content # 204
validation_error!(message) # 422
authentication_error!(message) # 401
not_found_error!(message) # 404
```

### 5. Auto-Representation

Entities are automatically applied based on naming convention:

- `User` model → `UserEntity`
- `Client` model → `ClientEntity`

This happens automatically in response helpers when you call `ok(user)` or
`created(user)`.

## Core Domain Models

### User

Represents a person in the system.

**Key attributes:**

- `email` - User's email address
- `first_name`, `last_name` - Name fields
- `role` - User's role in the system
- `country` - User's country
- `terms_accepted_at` - When user accepted terms

**Roles:**

- `client` - Company hiring talent
- `talent` - Individual on the platform
- `staff` - Internal Andela team member
- `admin` - Administrator

### Organization

Represents a company or entity.

**Key associations:**

- has_many :users
- has_many :memberships

### Role

Defines user permissions and access levels.

## Common Workflows

### User Authentication Flow

1. User submits email/password via `POST /api/sessions`
2. `AuthenticateUser` actor validates credentials
3. Two-factor code generated and sent
4. User verifies code via `POST /api/sessions/verify`
5. Session token returned on success

```ruby
# POST /api/sessions
result = AuthenticateUser.result(email:, password:)
if result.success?
  # Two-factor code sent
else
  authentication_error!(result.error)
end
```

### User Signup Flow

1. User submits registration via `POST /api/clients`
2. `SignUpClient` actor creates user and organization
3. Magic link email sent for verification
4. User clicks link to verify account

```ruby
# POST /api/clients
result = SignUpClient.result(user_attributes: params)
result.success? ? created(result.user) : validation_error!(result.error)
```

### API Request Flow

1. Request hits Grape endpoint
2. Parameter validation via `params do` block
3. Actor called for business logic
4. Response helper formats response
5. Entity serializes to JSON

## Andela-Specific Conventions

### Error Handling with `error:` Key

Always use `fail!(error: 'message')` in actors, never `fail!(errors: ...)`:

```ruby
# Correct
fail!(error: 'Invalid credentials')

# Incorrect - deprecated
fail!(errors: { email: 'is invalid' })
```

This is enforced by the `Andela/UseErrorInFail` RuboCop cop.

### Transaction Wrapping

Wrap multi-step operations in transactions:

```ruby
def call
  ActiveRecord::Base.transaction do
    create_user
    create_organization
    send_verification_email
  end
end
```

### Memoization in Actors

Use `memoize` for expensive operations:

```ruby
class ProcessUser < Actor
  input :user_id

  def call
    process(user)
  end

  private

  memoize def user
    User.find(user_id)
  end
end
```

### Logging

Use Rails logger with context:

```ruby
Rails.logger.info "Processing user:#{user.id} in organization:#{org.id}"
```

## Testing Philosophy

Andela follows TDD principles:

1. **Write failing test first** (Red)
2. **Implement minimum code to pass** (Green)
3. **Refactor while keeping tests green**

**Test structure:**

- `spec/actors/` - Actor unit tests using `.result()` and `.call()`
- `spec/api/` - API request specs
- `spec/models/` - Model specs
- `spec/factories/` - FactoryBot factories

**Detailed documentation:** See `testing-patterns.md`

## Common Gotchas

1. **Use `error:` not `errors:`** - The `errors:` key is deprecated in
   ServiceActor
2. **Auto-representation** - Entities are auto-applied, don't manually serialize
   unless needed
3. **Actor failures** - Use `result.success?` to check, errors in `result.error`
4. **Parameter validation** - Grape validates params before endpoint code runs
5. **Response helpers** - Always use helpers like `ok()`, never raw `render`

## File Naming Conventions

- Actors: `app/actors/create_user.rb` → `CreateUser`
- Entities: `app/entities/user_entity.rb` → `UserEntity`
- API endpoints: `app/api/users/create.rb` → `Api::Users::Create`
- Specs mirror source: `spec/actors/create_user_spec.rb`

## Further Reading

For specific patterns and implementations:

- Service objects → `service-objects.md`
- API development → `api-development.md`
- Database operations → `database-operations.md`
- Testing → `testing-patterns.md`
