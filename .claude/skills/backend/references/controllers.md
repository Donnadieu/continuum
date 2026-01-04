# Controllers in Ellis

This guide covers building controllers in Ellis, including both standard Rails
controllers and API controllers, using Pundit for authorization, and following
Rails conventions.

## Controller Architecture

Ellis has two main types of controllers:

### 1. Standard Rails Controllers

For web routes that render React components or serve HTML:

```
app/controllers/
├── application_controller.rb   # Base controller
├── matters_controller.rb
├── tasks_controller.rb
├── profiles_controller.rb
└── admin/
    ├── users_controller.rb
    └── matters_controller.rb
```

### 2. API Controllers

For JSON API endpoints:

```
app/controllers/api/
├── api_controller.rb           # API base controller
├── analytics_controller.rb
└── v1/
    ├── examples_controller.rb
    ├── flipper_controller.rb
    └── prepay/
        ├── matters_controller.rb
        └── tokens_controller.rb
```

## ApplicationController Base Class

All standard controllers inherit from `ApplicationController`:

```ruby
class ApplicationController < ActionController::Base
  include Devise::Controllers::Helpers
  include Pagy::Backend
  include Pundit::Authorization
  include JwtTokenAuthorization

  # CSRF protection for web requests
  protect_from_forgery

  # Authentication
  before_action :require_signed_in

  # Authorization
  after_action :verify_authorized, except: [:index], unless: :devise_controller?

  # Error handling
  rescue_from Pundit::NotAuthorizedError, with: :user_not_authorized

  private

  def user_not_authorized
    if request.xhr? || request.format.json?
      render json: {
               error: 'You are not authorized to perform this action.'
             },
             status: current_user.blank? ? :unauthorized : :forbidden
    else
      flash[:error] = 'You are not authorized to perform this action.'
      redirect_to(after_sign_in_path_for(current_user))
    end
  end
end
```

## Standard Rails Controller Pattern

### Simple Controller

```ruby
class ProfilesController < ApplicationController
  def index
    authorize :profiles, :index?
    react_route # Renders React component
  end

  def show
    @profile = User.friendly.find(params[:id])
    authorize @profile
    react_route
  end
end
```

### RESTful CRUD Controller

```ruby
class TasksController < ApplicationController
  before_action :set_task, only: %i[show edit update destroy]
  before_action :set_matter

  # GET /matters/:matter_id/tasks
  def index
    @tasks = policy_scope(@matter.tasks)

    respond_to do |format|
      format.html { react_route }
      format.json { render json: TaskBlueprint.render(@tasks) }
    end
  end

  # GET /matters/:matter_id/tasks/:id
  def show
    authorize @task
    react_route
  end

  # POST /matters/:matter_id/tasks
  def create
    @task = @matter.tasks.new(task_params)
    authorize @task

    if @task.save
      respond_to do |format|
        format.html { redirect_to [@matter, @task], notice: 'Task created.' }
        format.json do
          render json: TaskBlueprint.render(@task), status: :created
        end
      end
    else
      respond_to do |format|
        format.html { react_route }
        format.json do
          render json: {
                   error: 'Validation failed',
                   details: @task.errors.full_messages
                 },
                 status: :unprocessable_entity
        end
      end
    end
  end

  # PATCH/PUT /matters/:matter_id/tasks/:id
  def update
    authorize @task

    if @task.update(task_params)
      respond_to do |format|
        format.html { redirect_to [@matter, @task], notice: 'Task updated.' }
        format.json { render json: TaskBlueprint.render(@task) }
      end
    else
      respond_to do |format|
        format.html { react_route }
        format.json do
          render json: {
                   error: 'Validation failed',
                   details: @task.errors.full_messages
                 },
                 status: :unprocessable_entity
        end
      end
    end
  end

  # DELETE /matters/:matter_id/tasks/:id
  def destroy
    authorize @task
    @task.destroy

    respond_to do |format|
      format.html do
        redirect_to matter_tasks_url(@matter), notice: 'Task deleted.'
      end
      format.json { head :no_content }
    end
  end

  private

  def set_matter
    @matter = Matter.friendly.find(params[:matter_id])
  end

  def set_task
    @task = Task.find(params[:id])
  end

  def task_params
    params.require(:task).permit(:name, :description, :status, :due_date)
  end
end
```

### Service-Driven Controller

For complex operations, delegate to service objects:

```ruby
class MattersController < ApplicationController
  before_action :set_matter, only: %i[show edit update destroy complete]

  # POST /matters/:id/complete
  def complete
    authorize @matter, :complete?

    result = CompleteTask.call(@matter, current_user)

    if result
      respond_to do |format|
        format.html do
          redirect_to @matter, notice: 'Matter completed successfully.'
        end
        format.json { render json: MatterBlueprint.render(@matter) }
      end
    else
      respond_to do |format|
        format.html { redirect_to @matter, alert: 'Failed to complete matter.' }
        format.json do
          render json: {
                   error: 'Completion failed'
                 },
                 status: :unprocessable_entity
        end
      end
    end
  end

  # POST /matters/:id/batch_process
  def batch_process
    authorize @matter, :batch_process?

    # Use service object for complex multi-step operation
    BatchProcessMatters.call(
      matters: [@matter],
      user: current_user,
      options: batch_params
    )

    redirect_to @matter, notice: 'Batch processing started.'
  rescue StandardError => e
    Rails.logger.error "Batch process failed: #{e.message}"
    redirect_to @matter, alert: "Batch processing failed: #{e.message}"
  end

  private

  def set_matter
    @matter = Matter.friendly.find(params[:id])
  end

  def batch_params
    params.permit(:process_type, :notify_users, options: {})
  end
end
```

## Authorization with Pundit

### Policy Scope (for collections)

```ruby
def index
  # Use policy_scope for filtering collections based on user permissions
  @tasks = policy_scope(Task).where(matter_id: params[:matter_id])

  respond_to do |format|
    format.html { react_route }
    format.json { render json: TaskBlueprint.render(@tasks) }
  end
end
```

### Resource Authorization (for single resources)

```ruby
def show
  @task = Task.find(params[:id])
  authorize @task # Calls TaskPolicy#show?

  react_route
end

def update
  @task = Task.find(params[:id])
  authorize @task # Calls TaskPolicy#update?

  if @task.update(task_params)
    redirect_to @task, notice: 'Task updated.'
  else
    react_route
  end
end
```

### Custom Policy Actions

```ruby
def archive
  @task = Task.find(params[:id])
  authorize @task, :archive? # Calls TaskPolicy#archive?

  @task.update!(archived: true)
  redirect_to tasks_path, notice: 'Task archived.'
end

def bulk_update
  @tasks = Task.where(id: params[:task_ids])

  # Authorize each task
  @tasks.each { |task| authorize task, :update? }

  @tasks.update_all(status: params[:status])
  redirect_to tasks_path, notice: "#{@tasks.count} tasks updated."
end
```

### Skip Authorization

```ruby
def keepalive
  skip_authorization # Explicitly skip for utility endpoints

  render json: { unread_count: current_user.unread_count }
end
```

## React Integration

### Rendering React Components

Ellis uses React for the frontend. Controllers typically delegate to React:

```ruby
def show
  @matter = Matter.friendly.find(params[:id])
  authorize @matter

  # react_route renders the layout and lets React handle the view
  react_route
end

# Routes.js in React will match the path and render the appropriate component
```

### Passing Props to React Components

For Rails-rendered React components (legacy pattern):

```ruby
def show
  @matter = Matter.friendly.find(params[:id])
  authorize @matter

  # Pass data to React via the view
  @props = {
    matter: MatterBlueprint.render_as_hash(@matter, view: :detailed),
    user: UserBlueprint.render_as_hash(current_user)
  }

  react_route
end
```

### Dual HTML/JSON Responses

```ruby
def index
  @matters = policy_scope(Matter)

  respond_to do |format|
    format.html { react_route } # React handles the view
    format.json { render json: MatterBlueprint.render(@matters) } # API response
  end
end
```

## Strong Parameters

Always use strong parameters to whitelist allowed attributes:

### Basic Parameters

```ruby
def task_params
  params.require(:task).permit(
    :name,
    :description,
    :status,
    :due_date,
    :assignee_id
  )
end
```

### Nested Hashes and Arrays

```ruby
def matter_params
  params.require(:matter).permit(
    :name,
    :application_name,
    :destination_country_code,
    answers: {
    }, # Hash with any keys
    tag_ids: [], # Array of values
    metadata: %i[key1 key2] # Hash with specific keys
  )
end
```

### Nested Attributes

```ruby
def user_params
  params.require(:user).permit(
    :email,
    :first_name,
    :last_name,
    address_attributes: %i[id street city state zip],
    job_offers_attributes: %i[id company_id title salary _destroy]
  )
end
```

### Dynamic Parameters

```ruby
def filter_params
  params.permit(:status, :search, :sort, :order, :page)
end

def custom_params
  # Only permit if present
  permitted = %i[name description]
  permitted << :admin_notes if current_user.admin?

  params.require(:matter).permit(permitted)
end
```

## Before Actions and Callbacks

### Resource Loading

```ruby
class TasksController < ApplicationController
  before_action :set_matter
  before_action :set_task, only: %i[show edit update destroy complete]

  private

  def set_matter
    @matter = Matter.friendly.find(params[:matter_id])
  end

  def set_task
    @task = @matter.tasks.find(params[:id])
  rescue ActiveRecord::RecordNotFound
    respond_to do |format|
      format.html do
        redirect_to matter_tasks_url(@matter), alert: 'Task not found.'
      end
      format.json do
        render json: { error: 'Task not found' }, status: :not_found
      end
    end
  end
end
```

### Authentication Checks

```ruby
class Admin::UsersController < ApplicationController
  before_action :authenticate_admin!

  private

  def authenticate_admin!
    skip_authorization
    unless Pundit.policy(current_user, User).admin?
      redirect_to dashboard_path, flash: { error: 'Admin access required.' }
    end
  end
end
```

## Error Handling

### Record Not Found

```ruby
def show
  @matter = Matter.friendly.find(params[:id])
  authorize @matter
  react_route
rescue ActiveRecord::RecordNotFound
  respond_to do |format|
    format.html { redirect_to matters_url, alert: 'Matter not found.' }
    format.json do
      render json: { error: 'Matter not found' }, status: :not_found
    end
  end
end
```

### Validation Errors

```ruby
def create
  @task = Task.new(task_params)
  authorize @task

  if @task.save
    redirect_to @task, notice: 'Task created.'
  else
    respond_to do |format|
      format.html do
        flash.now[:error] = 'Failed to create task.'
        react_route
      end
      format.json do
        render json: {
                 error: 'Validation failed',
                 details: @task.errors.full_messages
               },
               status: :unprocessable_entity
      end
    end
  end
end
```

### Custom Errors

```ruby
def complete
  @task = Task.find(params[:id])
  authorize @task, :complete?

  CompleteTask.call(@task)
  redirect_to @task, notice: 'Task completed.'
rescue CompleteTask::TaskNotReadyError => e
  respond_to do |format|
    format.html { redirect_to @task, alert: e.message }
    format.json do
      render json: { error: e.message }, status: :unprocessable_entity
    end
  end
end
```

## Custom Actions

### Member Actions (act on single resource)

```ruby
# config/routes.rb
resources :tasks do
  member do
    post :complete
    post :archive
    get :preview
  end
end

# tasks_controller.rb
def complete
  @task = Task.find(params[:id])
  authorize @task, :complete?

  @task.update!(completed_at: Time.current)
  redirect_to @task, notice: 'Task completed.'
end
```

### Collection Actions (act on multiple resources)

```ruby
# config/routes.rb
resources :tasks do
  collection do
    get :archived
    post :bulk_update
    get :export
  end
end

# tasks_controller.rb
def archived
  @tasks = policy_scope(Task).where(archived: true)
  react_route
end

def bulk_update
  @tasks = Task.where(id: params[:task_ids])
  @tasks.each { |task| authorize task, :update? }

  @tasks.update_all(status: params[:status])
  redirect_to tasks_path, notice: "#{@tasks.count} tasks updated."
end
```

## Nested Resources

```ruby
# config/routes.rb
resources :matters do
  resources :tasks
  resources :documents
end

# tasks_controller.rb
class TasksController < ApplicationController
  before_action :set_matter
  before_action :set_task, only: %i[show edit update destroy]

  def index
    @tasks = policy_scope(@matter.tasks)
    react_route
  end

  def create
    @task = @matter.tasks.new(task_params)
    authorize @task

    if @task.save
      redirect_to [@matter, @task], notice: 'Task created.'
    else
      react_route
    end
  end

  private

  def set_matter
    @matter = Matter.friendly.find(params[:matter_id])
  end

  def set_task
    @task = @matter.tasks.find(params[:id])
  end

  def task_params
    params.require(:task).permit(:name, :description)
  end
end
```

## Filtering and Searching

### Simple Filtering

```ruby
def index
  @tasks = policy_scope(Task)

  # Apply filters
  @tasks = @tasks.where(status: params[:status]) if params[:status].present?
  @tasks = @tasks.where(assignee_id: params[:assignee_id]) if params[
    :assignee_id
  ].present?

  # Search
  @tasks = @tasks.search(params[:q]) if params[:q].present?

  respond_to do |format|
    format.html { react_route }
    format.json { render json: TaskBlueprint.render(@tasks) }
  end
end
```

### Query Object Pattern (Recommended)

```ruby
def index
  @tasks =
    TasksQuery.call(
      scope: policy_scope(Task),
      filters: filter_params,
      user: current_user
    )

  respond_to do |format|
    format.html { react_route }
    format.json { render json: TaskBlueprint.render(@tasks) }
  end
end

private

def filter_params
  params.permit(:status, :assignee_id, :search, :sort, :order)
end
```

## Pagination

Ellis uses `pagy` for pagination:

```ruby
class TasksController < ApplicationController
  include Pagy::Backend

  def index
    tasks_scope = policy_scope(Task)

    @pagy, @tasks = pagy(tasks_scope, items: 25)

    respond_to do |format|
      format.html { react_route } # Pagy data available in view
      format.json do
        render json: {
                 tasks: TaskBlueprint.render(@tasks),
                 pagination: pagy_metadata(@pagy)
               }
      end
    end
  end
end
```

## Flash Messages

```ruby
def create
  @task = Task.new(task_params)

  if @task.save
    redirect_to @task, notice: 'Task was successfully created.'
  else
    flash.now[:error] = 'Failed to create task.'
    react_route
  end
end

def destroy
  @task = Task.find(params[:id])
  @task.destroy

  redirect_to tasks_url, notice: 'Task was successfully deleted.'
end

# Flash types in Ellis:
# - notice (success)
# - alert (warning)
# - error (error)
```

## Redirects

```ruby
# Redirect to resource
redirect_to @task

# Redirect to path
redirect_to tasks_path

# Redirect to nested resource
redirect_to [@matter, @task]

# Redirect with flash
redirect_to @task, notice: 'Task created.'
redirect_to @task, alert: 'Something went wrong.'

# Redirect back with fallback
redirect_back fallback_location: tasks_path, notice: 'Updated.'

# Conditional redirect
if @task.save
  redirect_to @task
else
  redirect_to tasks_path, alert: 'Failed.'
end
```

## Respond To Format

```ruby
def create
  @task = Task.new(task_params)

  respond_to do |format|
    if @task.save
      format.html { redirect_to @task, notice: 'Task created.' }
      format.json { render json: TaskBlueprint.render(@task), status: :created }
      format.js # Renders create.js.erb for AJAX requests
    else
      format.html { react_route }
      format.json do
        render json: {
                 error: 'Validation failed',
                 details: @task.errors.full_messages
               },
               status: :unprocessable_entity
      end
      format.js # Renders error response
    end
  end
end
```

## Testing Controllers

### Controller Specs (Recommended)

Controller specs test the controller layer in isolation, focusing on:

- Correct instance variable assignments
- Authorization (Pundit)
- Response status and redirects
- Rendering the correct view/template
- Flash messages

```ruby
require 'rails_helper'

RSpec.describe TasksController, type: :controller do
  let(:user) { create(:user) }
  let(:matter) { create(:matter, user: user) }
  let(:task) { create(:task, matter: matter) }

  before { sign_in user }

  describe 'GET #index' do
    it 'assigns @tasks from policy_scope' do
      task # Create task

      get :index, params: { matter_id: matter.id }

      expect(assigns(:tasks)).to include(task)
      expect(response).to have_http_status(:ok)
    end

    it 'responds to JSON format' do
      get :index, params: { matter_id: matter.id }, format: :json

      expect(response).to have_http_status(:ok)
      expect(response.content_type).to include('application/json')
    end
  end

  describe 'GET #show' do
    it 'assigns @task and authorizes' do
      get :show, params: { matter_id: matter.id, id: task.id }

      expect(assigns(:task)).to eq(task)
      expect(response).to have_http_status(:ok)
    end

    it 'raises Pundit::NotAuthorizedError for unauthorized user' do
      other_user = create(:user)
      sign_in other_user

      expect do
        get :show, params: { matter_id: matter.id, id: task.id }
      end.to raise_error(Pundit::NotAuthorizedError)
    end
  end

  describe 'POST #create' do
    let(:valid_params) do
      {
        matter_id: matter.id,
        task: {
          name: 'New Task',
          description: 'Description'
        }
      }
    end

    let(:invalid_params) { { matter_id: matter.id, task: { name: '' } } }

    it 'creates a new task with valid params' do
      expect do post :create, params: valid_params end.to change(
        Task,
        :count
      ).by(1)

      expect(assigns(:task)).to be_persisted
      expect(response).to redirect_to([matter, Task.last])
      expect(flash[:notice]).to eq('Task created.')
    end

    it 'does not create task with invalid params' do
      expect do post :create, params: invalid_params end.not_to change(
        Task,
        :count
      )

      expect(assigns(:task)).to be_a_new(Task)
      expect(response).to have_http_status(:ok)
      expect(flash[:error]).to be_present
    end

    it 'returns JSON for API requests' do
      post :create, params: valid_params, format: :json

      expect(response).to have_http_status(:created)
      json = JSON.parse(response.body)
      expect(json['name']).to eq('New Task')
    end
  end

  describe 'PATCH #update' do
    let(:update_params) do
      { matter_id: matter.id, id: task.id, task: { name: 'Updated Task' } }
    end

    it 'updates the task with valid params' do
      patch :update, params: update_params

      expect(task.reload.name).to eq('Updated Task')
      expect(response).to redirect_to([matter, task])
      expect(flash[:notice]).to eq('Task updated.')
    end

    it 'does not update task with invalid params' do
      patch :update,
            params: {
              matter_id: matter.id,
              id: task.id,
              task: {
                name: ''
              }
            }

      expect(task.reload.name).not_to eq('')
      expect(response).to have_http_status(:ok)
      expect(flash[:error]).to be_present
    end

    it 'authorizes the task before updating' do
      expect(controller).to receive(:authorize).with(task)
      patch :update, params: update_params
    end
  end

  describe 'DELETE #destroy' do
    it 'destroys the task' do
      task # Create task

      expect do
        delete :destroy, params: { matter_id: matter.id, id: task.id }
      end.to change(Task, :count).by(-1)

      expect(response).to redirect_to(matter_tasks_url(matter))
      expect(flash[:notice]).to eq('Task deleted.')
    end

    it 'authorizes the task before destroying' do
      expect(controller).to receive(:authorize).with(task)
      delete :destroy, params: { matter_id: matter.id, id: task.id }
    end
  end

  describe 'authorization' do
    it 'uses policy_scope for index action' do
      expect(controller).to receive(:policy_scope).with(Task).and_call_original
      get :index, params: { matter_id: matter.id }
    end

    it 'calls authorize for show action' do
      expect(controller).to receive(:authorize).with(task)
      get :show, params: { matter_id: matter.id, id: task.id }
    end
  end

  describe 'before_actions' do
    it 'sets @matter before actions' do
      get :index, params: { matter_id: matter.id }
      expect(assigns(:matter)).to eq(matter)
    end

    it 'sets @task for member actions' do
      get :show, params: { matter_id: matter.id, id: task.id }
      expect(assigns(:task)).to eq(task)
    end
  end
end
```

### Testing Custom Actions

```ruby
describe 'POST #complete' do
  it 'marks task as complete' do
    post :complete, params: { matter_id: matter.id, id: task.id }

    expect(task.reload.completed_at).to be_present
    expect(response).to redirect_to([matter, task])
    expect(flash[:notice]).to eq('Task completed successfully.')
  end

  it 'calls the service object' do
    expect(CompleteTask).to receive(:call).with(task, user).and_return(true)
    post :complete, params: { matter_id: matter.id, id: task.id }
  end

  it 'handles service errors gracefully' do
    allow(CompleteTask).to receive(:call).and_raise(
      StandardError,
      'Task cannot be completed'
    )

    post :complete, params: { matter_id: matter.id, id: task.id }

    expect(response).to redirect_to([matter, task])
    expect(flash[:alert]).to include('Task cannot be completed')
  end

  it 'authorizes with custom policy method' do
    expect(controller).to receive(:authorize).with(task, :complete?)
    post :complete, params: { matter_id: matter.id, id: task.id }
  end
end
```

### Testing Filters and Callbacks

```ruby
describe 'filtering' do
  let!(:active_task) { create(:task, matter: matter, status: 'active') }
  let!(:completed_task) { create(:task, matter: matter, status: 'completed') }

  it 'filters by status' do
    get :index, params: { matter_id: matter.id, status: 'active' }

    expect(assigns(:tasks)).to include(active_task)
    expect(assigns(:tasks)).not_to include(completed_task)
  end

  it 'applies search query' do
    searchable_task = create(:task, matter: matter, name: 'Find me')

    get :index, params: { matter_id: matter.id, q: 'Find me' }

    expect(assigns(:tasks)).to include(searchable_task)
  end
end
```

### Testing Error Handling

```ruby
describe 'error handling' do
  describe 'RecordNotFound' do
    it 'redirects to index with alert for HTML requests' do
      get :show, params: { matter_id: matter.id, id: 'nonexistent' }

      expect(response).to redirect_to(matter_tasks_url(matter))
      expect(flash[:alert]).to eq('Task not found.')
    end

    it 'returns 404 for JSON requests' do
      get :show,
          params: {
            matter_id: matter.id,
            id: 'nonexistent'
          },
          format: :json

      expect(response).to have_http_status(:not_found)
      json = JSON.parse(response.body)
      expect(json['error']).to eq('Task not found')
    end
  end

  describe 'validation errors' do
    it 'sets flash error and re-renders form' do
      post :create, params: { matter_id: matter.id, task: { name: '' } }

      expect(flash[:error]).to eq('Failed to create task.')
      expect(response).to have_http_status(:ok)
    end
  end
end
```

### Testing Strong Parameters

```ruby
describe 'strong parameters' do
  it 'permits allowed attributes' do
    allowed_params = { name: 'Task', description: 'Desc', status: 'active' }
    params = ActionController::Parameters.new(task: allowed_params)

    expect(controller.send(:task_params).to_h).to eq(
      allowed_params.stringify_keys
    )
  end

  it 'filters unpermitted attributes' do
    params =
      ActionController::Parameters.new(task: { name: 'Task', admin_only: true })

    controller.params = params
    expect(controller.send(:task_params).to_h).not_to have_key('admin_only')
  end
end
```

### Testing Format Responses

```ruby
describe 'format responses' do
  describe 'HTML format' do
    it 'renders react_route for index' do
      get :index, params: { matter_id: matter.id }

      expect(response).to have_http_status(:ok)
      expect(response).to render_template(:react_route)
    end
  end

  describe 'JSON format' do
    it 'returns JSON for index' do
      get :index, params: { matter_id: matter.id }, format: :json

      expect(response).to have_http_status(:ok)
      expect(response.content_type).to include('application/json')

      json = JSON.parse(response.body)
      expect(json).to be_an(Array)
    end

    it 'returns task blueprint for show' do
      get :show, params: { matter_id: matter.id, id: task.id }, format: :json

      json = JSON.parse(response.body)
      expect(json['id']).to eq(task.id)
      expect(json['name']).to eq(task.name)
    end
  end
end
```

## Best Practices Summary

1. **Inherit from ApplicationController** for web controllers, `ApiController`
   for APIs
2. **Use Pundit for authorization** - `authorize` for single resources,
   `policy_scope` for collections
3. **Keep controllers skinny** - delegate complex logic to service objects
4. **Use react_route** for React-rendered views
5. **Strong parameters** - always whitelist permitted attributes
6. **Before actions** - set resources, check authentication/authorization
7. **Respond to multiple formats** - HTML for web, JSON for API
8. **Flash messages** - provide user feedback (notice, alert, error)
9. **Error handling** - rescue from exceptions, render appropriate responses
10. **Custom actions** - use member/collection routes for non-CRUD actions
11. **Nested resources** - follow Rails conventions for resource hierarchy
12. **Query objects** - extract complex filtering/searching logic
13. **Pagination** - use pagy for large collections
14. **Controller specs** - comprehensive test coverage focusing on:
    - Instance variable assignments (`assigns(:resource)`)
    - Authorization checks (Pundit calls)
    - Response status codes and redirects
    - Flash messages
    - Format-specific responses (HTML/JSON)
    - Error handling
