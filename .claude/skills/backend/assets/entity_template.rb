# frozen_string_literal: true

# Grape-Entity template for Andela API serialization
#
# Usage:
# 1. Replace Resource with your model name (e.g., User, Organization, Role)
# 2. Add fields to expose in JSON output
# 3. Use block syntax for computed fields
# 4. Entity is auto-used when model name matches (UserEntity for User)
#
# Auto-representation:
# When using `created(@user)` or `ok(@user)`, the ResponseHelpers
# automatically find and use UserEntity if it exists.

class ResourceEntity < ApplicationEntity
  # === BASIC FIELD EXPOSURE ===

  # Simple field exposure
  expose :id
  expose :name
  expose :email
  expose :created_at
  expose :updated_at

  # === COMPUTED FIELDS ===

  # Block syntax for transformations
  expose(:status) { |resource| resource.status.titleize }

  # Method call on the resource
  expose(:role) { |resource| resource.role.name }

  # Boolean field
  expose(:active) { |resource| resource.active? }

  # Date formatting
  expose(:formatted_date) { |resource| resource.created_at&.strftime('%Y-%m-%d') }

  # === CONDITIONAL EXPOSURE ===

  # Expose only if condition is met
  expose :admin_notes, if: ->(resource, _options) { resource.admin_notes.present? }

  # Expose based on options passed during serialization
  expose :sensitive_data, if: ->(_, options) { options[:include_sensitive] }

  # === NESTED/ASSOCIATED DATA ===

  # Expose nested hash
  expose :address do |resource|
    {
      street: resource.street,
      city: resource.city,
      country: resource.country
    }
  end

  # Expose array of simple values
  expose(:tags) { |resource| resource.tags.pluck(:name) }

  # === USING OTHER ENTITIES ===

  # For associations, use `with:` in the API endpoint:
  # present @user, with: UserEntity, include: [:organization]
  #
  # Or expose inline:
  expose :organization do |resource|
    OrganizationEntity.represent(resource.organization) if resource.organization
  end
end

# === USAGE EXAMPLES ===

# In Grape endpoint:
#
# # Auto-representation (ResponseHelpers finds ResourceEntity automatically)
# created(@resource)
# ok(@resource)
#
# # Explicit entity usage
# present @resource, with: ResourceEntity
#
# # With options
# present @resource, with: ResourceEntity, include_sensitive: true
#
# # Collection
# present @resources, with: ResourceEntity

# === INHERITANCE ===

# All entities inherit from ApplicationEntity:
#
# class ApplicationEntity < Grape::Entity
# end
#
# This allows shared behavior across all entities if needed.
