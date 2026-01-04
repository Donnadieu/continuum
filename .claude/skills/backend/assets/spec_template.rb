# frozen_string_literal: true

require 'rails_helper'

# RSpec test template for Andela backend development
#
# Usage:
# 1. Replace ActorName/ResourceName with your class name
# 2. Set up test data with FactoryBot
# 3. Write tests following TDD (Red-Green-Refactor)
# 4. Test happy path, edge cases, and error conditions

# === ACTOR SPEC EXAMPLE ===

RSpec.describe AuthenticateUser do
  let(:email) { 'user@example.com' }
  let(:password) { 'password123' }
  let!(:user) { create(:user, email: email, password: password) }

  describe '.result' do
    context 'with valid credentials' do
      it 'returns a successful result' do
        result = described_class.result(email: email, password: password)

        expect(result).to be_success
        expect(result.user).to eq(user)
      end

      it 'generates two factor code' do
        result = described_class.result(email: email, password: password)

        expect(result.user.two_factor_code).to be_present
        expect(result.user.two_factor_expires_at).to be > Time.current
      end
    end

    context 'with invalid email' do
      it 'returns a failure result' do
        result = described_class.result(email: 'wrong@example.com', password: password)

        expect(result).to be_failure
        expect(result.error).to eq('Wrong email or password')
      end
    end

    context 'with invalid password' do
      it 'returns a failure result' do
        result = described_class.result(email: email, password: 'wrongpassword')

        expect(result).to be_failure
        expect(result.error).to eq('Wrong email or password')
      end
    end
  end

  describe '.call' do
    context 'with valid credentials' do
      it 'returns the result with user' do
        result = described_class.call(email: email, password: password)
        expect(result.user).to eq(user)
      end
    end

    context 'with invalid credentials' do
      it 'raises ServiceActor::Failure' do
        expect do
          described_class.call(email: 'wrong@example.com', password: password)
        end.to raise_error(ServiceActor::Failure)
      end
    end
  end
end

# === API SPEC EXAMPLE ===

RSpec.describe Api::Clients::Create do
  include EmailHelpers
  include UserCreationHelpers

  let(:valid_attributes) do
    {
      email: 'test.user@example.com',
      first_name: 'Test',
      last_name: 'User',
      country: 'United States',
      terms_accepted: true
    }
  end

  describe 'POST /api/clients' do
    context 'with valid attributes' do
      it 'creates a new user' do
        expect do
          post '/api/clients', params: valid_attributes
        end.to change(User, :count).by(1)
      end

      it 'returns created status' do
        post '/api/clients', params: valid_attributes

        expect(response).to have_http_status(:created)
      end

      it 'returns the user data' do
        post '/api/clients', params: valid_attributes

        expect(parsed_response[:email]).to eq('test.user@example.com')
        expect(parsed_response[:first_name]).to eq('Test')
      end

      it 'sends magic link email' do
        expect do
          post '/api/clients', params: valid_attributes
        end.to change { emails_to('test.user@example.com').count }.by(1)
      end
    end

    context 'with invalid attributes' do
      it 'returns unprocessable entity for missing email' do
        post '/api/clients', params: valid_attributes.except(:email)

        expect(response).to have_http_status(:bad_request)
      end

      it 'returns error for duplicate email' do
        create(:user, email: 'test.user@example.com')

        post '/api/clients', params: valid_attributes

        expect(response).to have_http_status(:unprocessable_entity)
        expect(parsed_response[:error]).to include('email')
      end
    end

    context 'with authentication required endpoint' do
      let(:user) { create(:user) }

      it 'returns unauthorized without token' do
        post '/api/protected-endpoint', params: {}

        expect(response).to have_http_status(:unauthorized)
      end

      it 'succeeds with valid token' do
        post '/api/protected-endpoint',
             params: {},
             headers: auth_headers_for(user)

        expect(response).to have_http_status(:ok)
      end
    end
  end

  # Helper to parse JSON response
  def parsed_response
    JSON.parse(response.body, symbolize_names: true)
  end
end

# === MODEL SPEC EXAMPLE ===

RSpec.describe User, type: :model do
  describe 'associations' do
    it { is_expected.to belong_to(:organization).optional }
    it { is_expected.to belong_to(:role) }
  end

  describe 'validations' do
    it { is_expected.to validate_presence_of(:email) }
    it { is_expected.to validate_presence_of(:first_name) }
    it { is_expected.to validate_presence_of(:last_name) }

    it 'validates email uniqueness' do
      create(:user, email: 'test@example.com')
      user = build(:user, email: 'test@example.com')

      expect(user).not_to be_valid
      expect(user.errors[:email]).to include('has already been taken')
    end
  end

  describe '.find_by_credentials' do
    let(:password) { 'password123' }
    let!(:user) { create(:user, email: 'test@example.com', password: password) }

    it 'returns user for valid credentials' do
      result = described_class.find_by_credentials('test@example.com', password)
      expect(result).to eq(user)
    end

    it 'returns nil for invalid email' do
      result = described_class.find_by_credentials('wrong@example.com', password)
      expect(result).to be_nil
    end

    it 'returns nil for invalid password' do
      result = described_class.find_by_credentials('test@example.com', 'wrongpassword')
      expect(result).to be_nil
    end
  end

  describe '#role?' do
    let(:admin_role) { create(:role, name: 'admin') }
    let(:user) { create(:user, role: admin_role) }

    it 'returns true for matching role' do
      expect(user.role?(:admin)).to be(true)
    end

    it 'returns false for non-matching role' do
      expect(user.role?(:client)).to be(false)
    end
  end
end

# === FACTORY EXAMPLE ===
#
# FactoryBot.define do
#   factory :user do
#     sequence(:email) { |n| "testuser#{n}@example.com" }
#     password { "testpass#{rand(1000)}" }
#     first_name { 'Test' }
#     last_name { 'User' }
#     country { 'US' }
#     role { association(:role) }
#
#     trait :admin do
#       role { Role.admin }
#     end
#
#     trait :client do
#       transient { domain { email.split('@').last } }
#       role { Role.client }
#       organization { association(:organization, domain: domain) }
#     end
#
#     trait :verified do
#       last_login_at { Time.current }
#     end
#
#     trait :with_magic_link do
#       magic_link_token { Digest::SHA256.hexdigest(SecureRandom.hex) }
#       magic_link_expires_at { 10.minutes.from_now }
#     end
#   end
# end

# === SPEC HELPERS ===
#
# # In spec/api/support/api_spec_helpers.rb
# module ApiSpecHelpers
#   def auth_headers_for(user)
#     { Authorization: "Bearer #{create_jwt_for(user)}" }
#   end
#
#   def parsed_response
#     JSON.parse(response.body, symbolize_names: true)
#   end
#
#   def create_jwt_for(user)
#     JsonWebToken.encode(user_id: user.id)
#   end
# end
#
# # In spec/api/support/email_helpers.rb
# module EmailHelpers
#   def emails_to(address)
#     ActionMailer::Base.deliveries.select do |email|
#       email.to.include?(address)
#     end
#   end
# end
#
# # Mock actor result helper
# def mock_successful_actor_result(actor_klass, **outputs)
#   double(ServiceActor::Result, success?: true, failure?: false, **outputs)
# end
#
# def mock_failed_actor_result(error_message)
#   double(ServiceActor::Result, success?: false, failure?: true, error: error_message)
# end
