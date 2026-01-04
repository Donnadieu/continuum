# frozen_string_literal: true

# Grape API endpoint template for Andela
#
# Usage:
# 1. Replace Resource/resources with your resource name
# 2. Define params block for input validation
# 3. Call actors for business logic
# 4. Use response helpers for consistent responses
#
# File location: app/api/resources/create.rb (or show.rb, update.rb, etc.)

module Api
  module Resources
    class Create < Grape::API
      # Description shown in API documentation
      desc 'Create a new resource'

      # === PARAMETER VALIDATION ===

      params do
        # Required parameters
        requires :name, type: String, desc: 'Resource name'
        requires :email, type: String, desc: 'Email address'

        # Optional parameters
        optional :description, type: String, desc: 'Resource description'
        optional :active, type: Boolean, default: true

        # Nested parameters
        optional :address, type: Hash do
          optional :street, type: String
          optional :city, type: String
          optional :country, type: String
        end

        # Array parameters
        optional :tags, type: Array[String], desc: 'List of tags'

        # Enum validation
        optional :status, type: String, values: %w[draft active archived]

        # Custom validation
        optional :phone, type: String, regexp: /\A\+?[\d\s-]+\z/
      end

      # === ENDPOINT IMPLEMENTATION ===

      post do
        # Call actor for business logic
        result = CreateResource.result(
          attributes: declared(params, include_missing: false),
          current_user: current_user
        )

        if result.success?
          # 201 Created with auto-representation
          created(result.resource)
        else
          # Return validation error
          validation_error!(result.error)
        end
      end
    end

    # === OTHER ENDPOINT EXAMPLES ===

    class Show < Grape::API
      desc 'Get a resource by ID'

      params do
        requires :id, type: Integer, desc: 'Resource ID'
      end

      get ':id' do
        resource = Resource.find(params[:id])
        ok(resource)
      rescue ActiveRecord::RecordNotFound
        not_found_error!('Resource not found')
      end
    end

    class Update < Grape::API
      desc 'Update a resource'

      params do
        requires :id, type: Integer, desc: 'Resource ID'
        optional :name, type: String
        optional :email, type: String
        optional :active, type: Boolean
      end

      patch ':id' do
        result = UpdateResource.result(
          id: params[:id],
          attributes: declared(params, include_missing: false).except(:id),
          current_user: current_user
        )

        if result.success?
          ok(result.resource)
        else
          validation_error!(result.error)
        end
      end
    end

    class Destroy < Grape::API
      desc 'Delete a resource'

      params do
        requires :id, type: Integer, desc: 'Resource ID'
      end

      delete ':id' do
        result = DestroyResource.result(
          id: params[:id],
          current_user: current_user
        )

        if result.success?
          no_content
        else
          validation_error!(result.error)
        end
      end
    end

    # === ROOT MOUNTING ===

    class Root < Grape::API
      namespace :resources do
        mount Create
        mount Show
        mount Update
        mount Destroy
      end
    end
  end
end

# === RESPONSE HELPERS REFERENCE ===
#
# Success responses:
#   ok(payload)        # 200, auto-represents with entity
#   created(payload)   # 201, auto-represents with entity
#   accepted(payload)  # 202
#   no_content         # 204
#
# Error responses:
#   bad_request_error!(message)
#   validation_error!(errors)
#   authentication_error!(message)
#   not_found_error!(message)
#
# === AUTHENTICATION ===
#
# Use authenticate! helper:
#   authenticate!                    # Requires any authenticated user
#   authenticate!(as: :admin)        # Requires admin role
#   authenticate!(as: :staff)        # Requires staff role
#
# Access current user:
#   current_user                     # Returns authenticated user or nil
