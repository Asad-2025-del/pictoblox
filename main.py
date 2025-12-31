"""
FastAPI Backend for Blockly-based Visual Programming Platform
Main Application Entry Point
"""

from services.arduino_generator import generate_arduino_code
from services.arduino_uploader import upload_code as upload_to_arduino
from services.arduino_generator import generate_arduino_code
from schemas import Block as BlockSchema
from datetime import timezone
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from typing import List
import datetime
import models
import schemas
import crud
import auth
from database import engine, get_db
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import serial




# Create database tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Blockly Platform API",
    description="Backend API for Visual Programming Platform like PictoBlox",
    version="1.0.0",
    tags_metadata=[
        {
            "name": "Authentication",
            "description": "User registration, login, and profile management endpoints."
        },
        {
            "name": "Projects",
            "description": "Project management operations - create, read, update, delete, and duplicate projects."
        },
        {
            "name": "Sprites",
            "description": "Sprite management - create, update, delete sprites, manage positions, rotation, size, visibility, and layer ordering."
        },
        {
            "name": "Costumes",
            "description": "Costume management for sprites - create, upload, update, delete costumes and set active costume."
        },
        {
            "name": "Backdrops",
            "description": "Backdrop management for stage backgrounds - create, upload, update, and delete backdrops."
        },
        {
            "name": "Stage",
            "description": "Stage settings and configuration - dimensions, backdrop, audio, video, and performance settings."
        },
        {
            "name": "Variables",
            "description": "Variable management - create, read, update, delete global and sprite-specific variables."
        },
        {
            "name": "Lists",
            "description": "List management - create, read, update, delete global and sprite-specific lists."
        },
        {
            "name": "Code Execution",
            "description": "Execute Python or JavaScript code in a sandboxed environment with timeout and resource limits."
        },
        {
            "name": "Assets",
            "description": "General asset management - upload, list, and delete project assets (sprites, sounds, images, videos)."
        },
        {
            "name": "Library",
            "description": "Access pre-made sprites and backdrops from the library and add them to projects."
        },
        {
            "name": "Sharing",
            "description": "Project sharing and collaboration features - share projects with other users with permissions."
        },
        {
            "name": "Health",
            "description": "Health check and service status endpoints."
        },
        {
            "name": "Hardware",
            "description": "Connected hardware devices (Arduino, ESP32, sensors) - manage devices, pins, timers, and states."
        },

    ]
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Add your frontend URLs
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# ============================================================================
# AUTHENTICATION ENDPOINTS
# ============================================================================

@app.post("/api/v1/register", response_model=schemas.User, status_code=status.HTTP_201_CREATED, tags=["Authentication"])
def register_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    db_user = crud.get_user_by_email(db, email=user.email)
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    db_user = crud.get_user_by_username(db, username=user.username)
    if db_user:
        raise HTTPException(status_code=400, detail="Username already taken")
    
    return crud.create_user(db=db, user=user)


@app.post("/api/v1/token", response_model=schemas.Token, tags=["Authentication"])   
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Login and get access token"""
    user = auth.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/api/v1/users/me", response_model=schemas.User, tags=["Authentication"])
def read_users_me(current_user: models.User = Depends(auth.get_current_user)):
    """Get current user information"""
    return current_user


@app.put("/api/v1/users/me", response_model=schemas.User, tags=["Authentication"])
def update_user_profile(
    user_update: schemas.UserUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Update current user profile"""
    return crud.update_user(db, current_user.id, user_update)


# ============================================================================
# PROJECT MANAGEMENT ENDPOINTS
# ============================================================================

@app.post("/api/v1/projects", response_model=schemas.Project, status_code=status.HTTP_201_CREATED, tags=["Projects"])
def create_project(
    project: schemas.ProjectCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new project"""
    return crud.create_project(db=db, project=project, user_id=current_user.id)


@app.get("/api/v1/projects", response_model=List[schemas.Project], tags=["Projects"])
def list_projects(
    skip: int = 0,
    limit: int = 100,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """List all projects for current user"""
    return crud.get_user_projects(db, user_id=current_user.id, skip=skip, limit=limit)


@app.get("/api/v1/projects/{project_id}", response_model=schemas.Project, tags=["Projects"])
def get_project(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific project"""
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized to access this project")
    
    return project


@app.put("/api/v1/projects/{project_id}", response_model=schemas.Project, tags=["Projects"])
def update_project(
    project_id: int,
    project_update: schemas.ProjectUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Update a project"""
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this project")
    
    return crud.update_project(db, project_id=project_id, project_update=project_update)


@app.delete("/api/v1/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Projects"])
def delete_project(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a project"""
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this project")
    
    crud.delete_project(db, project_id=project_id)
    return None


@app.post("/api/v1/projects/{project_id}/duplicate", response_model=schemas.Project, tags=["Projects"])
def duplicate_project(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Duplicate/clone a project"""
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized to duplicate this project")
    
    return crud.duplicate_project(db, project_id=project_id, user_id=current_user.id)


# ============================================================================
# CODE EXECUTION ENDPOINTS
# ============================================================================

@app.post("/api/v1/execute", response_model=schemas.ExecutionResult, tags=["Code Execution"])
def execute_code(
    execution: schemas.CodeExecution,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Execute code in sandbox"""
    from sandbox import execute_python_code
    
    result = execute_python_code(
        code=execution.code,
        language=execution.language,
        timeout=execution.timeout
    )
    
    # Log execution
    crud.create_execution_log(
        db=db,
        user_id=current_user.id,
        project_id=execution.project_id,
        code=execution.code,
        language=execution.language,
        output=result["output"],
        error=result["error"],
        execution_time=result["execution_time"]
    )
    
    return result


# ============================================================================
# ASSET MANAGEMENT ENDPOINTS
# ============================================================================

@app.post("/api/v1/projects/{project_id}/assets", response_model=schemas.Asset, tags=["Assets"])
def upload_asset(
    project_id: int,
    asset: schemas.AssetCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Upload an asset (sprite, sound, backdrop, etc.)"""
    project = crud.get_project(db, project_id=project_id)
    if not project or project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.create_asset(db=db, asset=asset, project_id=project_id)


@app.get("/api/v1/projects/{project_id}/assets", response_model=List[schemas.Asset], tags=["Assets"])
def list_assets(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """List all assets for a project"""
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.get_project_assets(db, project_id=project_id)


@app.delete("/api/v1/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Assets"])
def delete_asset(
    asset_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Delete an asset"""
    asset = crud.get_asset(db, asset_id=asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    project = crud.get_project(db, project_id=asset.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    crud.delete_asset(db, asset_id=asset_id)
    return None


# ============================================================================
# SHARING & COLLABORATION
# ============================================================================

@app.get("/api/v1/projects/list/public", response_model=List[schemas.Project], tags=["Projects"])
def list_public_projects(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """List all public projects"""
    return crud.get_public_projects(db, skip=skip, limit=limit)


@app.post("/api/v1/projects/{project_id}/share", tags=["Sharing"])
def share_project(
    project_id: int,
    share_data: schemas.ProjectShare,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Share project with other users"""
    project = crud.get_project(db, project_id=project_id)
    if not project or project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.share_project(db, project_id=project_id, share_with_user_id=share_data.user_id)


"""
Add these API endpoints to your existing main.py file
Append after your existing endpoints (before if __name__ == "__main__")
"""

from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import models
import schemas
import auth
from database import get_db
import base64
from io import BytesIO
from PIL import Image


# ============================================================================
# SPRITE MANAGEMENT ENDPOINTS
# ============================================================================

@app.post("/api/v1/sprites", response_model=schemas.Sprite, status_code=status.HTTP_201_CREATED, tags=["Sprites"])
def create_sprite(
    sprite: schemas.SpriteCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new sprite in a project"""
    # Verify user owns the project
    project = crud.get_project(db, sprite.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this project")
    
    # Check sprite limit (optional)
    existing_sprites = crud.get_project_sprites(db, sprite.project_id)
    if len(existing_sprites) >= 100:  # Max 100 sprites per project
        raise HTTPException(status_code=400, detail="Maximum sprite limit reached")
    
    return crud.create_sprite(db=db, sprite=sprite)


@app.get("/api/v1/projects/{project_id}/sprites", response_model=List[schemas.SpriteWithCostumes], tags=["Sprites"])
def list_project_sprites(
    project_id: int,
    include_costumes: bool = Query(True),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get all sprites for a project"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Check access rights
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized to access this project")
    
    return crud.get_project_sprites(db, project_id=project_id, include_costumes=include_costumes)


@app.get("/api/v1/sprites/{sprite_id}", response_model=schemas.SpriteComplete, tags=["Sprites"])
def get_sprite(
    sprite_id: int,
    include_costumes: bool = Query(True),
    include_variables: bool = Query(False),
    include_lists: bool = Query(False),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get a single sprite with optional related data"""
    sprite = crud.get_sprite(db, sprite_id, include_costumes, include_variables, include_lists)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    # Check access rights
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return sprite


@app.put("/api/v1/sprites/{sprite_id}", response_model=schemas.Sprite, tags=["Sprites"])
def update_sprite(
    sprite_id: int,
    sprite_update: schemas.SpriteUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Update a sprite"""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    # Check ownership
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.update_sprite(db, sprite_id=sprite_id, sprite_update=sprite_update)


@app.delete("/api/v1/sprites/{sprite_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Sprites"])
def delete_sprite(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a sprite"""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    crud.delete_sprite(db, sprite_id=sprite_id)
    return None


@app.post("/api/v1/sprites/{sprite_id}/duplicate", response_model=schemas.Sprite, tags=["Sprites"])
def duplicate_sprite(
    sprite_id: int,
    new_name: Optional[str] = None,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Duplicate/clone a sprite with all costumes"""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    duplicated = crud.duplicate_sprite(db, sprite_id, new_name)
    if not duplicated:
        raise HTTPException(status_code=500, detail="Failed to duplicate sprite")
    
    return duplicated


@app.put("/api/v1/projects/{project_id}/sprites/reorder", tags=["Sprites"])
def reorder_sprites(
    project_id: int,
    reorder_data: schemas.LayerReorderRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Reorder sprite layers (z-index)"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    success = crud.reorder_sprite_layers(db, project_id, reorder_data.sprite_orders)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to reorder sprites")
    
    return {"message": "Sprites reordered successfully"}


@app.put("/api/v1/sprites/{sprite_id}/front", response_model=schemas.Sprite, tags=["Sprites"])
def bring_to_front(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Bring sprite to front (top layer)"""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.bring_sprite_to_front(db, sprite_id)


@app.put("/api/v1/sprites/{sprite_id}/back", response_model=schemas.Sprite, tags=["Sprites"])
def send_to_back(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Send sprite to back (bottom layer)"""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.send_sprite_to_back(db, sprite_id)


# ============================================================================
# SPRITE ACTION ENDPOINTS (Runtime operations)
# ============================================================================

@app.put("/api/v1/sprites/{sprite_id}/move", tags=["Sprites"])
def move_sprite(
    sprite_id: int,
    move_data: schemas.MoveSpriteRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Move sprite to position"""
    sprite_update = schemas.SpriteUpdate(
        x_position=move_data.x_position,
        y_position=move_data.y_position
    )
    updated = crud.update_sprite(db, sprite_id, sprite_update)
    if not updated:
        raise HTTPException(status_code=404, detail="Sprite not found")
    return updated


@app.put("/api/v1/sprites/{sprite_id}/rotate", tags=["Sprites"])
def rotate_sprite(
    sprite_id: int,
    rotate_data: schemas.RotateSpriteRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Rotate sprite to direction"""
    sprite_update = schemas.SpriteUpdate(direction=rotate_data.direction)
    updated = crud.update_sprite(db, sprite_id, sprite_update)
    if not updated:
        raise HTTPException(status_code=404, detail="Sprite not found")
    return updated


@app.put("/api/v1/sprites/{sprite_id}/size", tags=["Sprites"])
def change_sprite_size(
    sprite_id: int,
    size_data: schemas.SizeSpriteRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Change sprite size"""
    sprite_update = schemas.SpriteUpdate(size=size_data.size)
    updated = crud.update_sprite(db, sprite_id, sprite_update)
    if not updated:
        raise HTTPException(status_code=404, detail="Sprite not found")
    return updated


@app.put("/api/v1/sprites/{sprite_id}/visibility", tags=["Sprites"])
def set_sprite_visibility(
    sprite_id: int,
    visibility_data: schemas.VisibilityRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Show/hide sprite"""
    sprite_update = schemas.SpriteUpdate(is_visible=visibility_data.is_visible)
    updated = crud.update_sprite(db, sprite_id, sprite_update)
    if not updated:
        raise HTTPException(status_code=404, detail="Sprite not found")
    return updated


# ============================================================================
# COSTUME MANAGEMENT ENDPOINTS
# ============================================================================

@app.post("/api/v1/costumes", response_model=schemas.Costume, status_code=status.HTTP_201_CREATED, tags=["Costumes"])
def create_costume(
    costume: schemas.CostumeCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new costume"""
    sprite = crud.get_sprite(db, costume.sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.create_costume(db=db, costume=costume)


@app.post("/api/v1/costumes/upload", response_model=schemas.Costume, tags=["Costumes"])
async def upload_costume_image(
    sprite_id: int,
    name: str,
    file: UploadFile = File(...),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Upload costume image file"""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Validate file type
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    # Read and process image
    contents = await file.read()
    
    # Convert to base64
    image_base64 = base64.b64encode(contents).decode('utf-8')
    
    # Get image dimensions
    try:
        img = Image.open(BytesIO(contents))
        width, height = img.size
    except:
        width, height = None, None
    
    # Get next costume order
    existing_costumes = crud.get_sprite_costumes(db, sprite_id)
    costume_order = len(existing_costumes)
    
    # Create costume
    costume_data = schemas.CostumeCreate(
        sprite_id=sprite_id,
        name=name,
        image_data=image_base64,
        mime_type=file.content_type,
        width=width,
        height=height,
        center_x=width // 2 if width else 0,
        center_y=height // 2 if height else 0,
        costume_order=costume_order
    )
    
    return crud.create_costume(db, costume_data)


@app.get("/api/v1/sprites/{sprite_id}/costumes", response_model=List[schemas.Costume], tags=["Costumes"])
def list_sprite_costumes(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get all costumes for a sprite"""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    return crud.get_sprite_costumes(db, sprite_id=sprite_id)


@app.put("/api/v1/costumes/{costume_id}", response_model=schemas.Costume, tags=["Costumes"])
def update_costume(
    costume_id: int,
    costume_update: schemas.CostumeUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Update a costume"""
    costume = crud.get_costume(db, costume_id)
    if not costume:
        raise HTTPException(status_code=404, detail="Costume not found")
    
    sprite = crud.get_sprite(db, costume.sprite_id)
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.update_costume(db, costume_id=costume_id, costume_update=costume_update)


@app.delete("/api/v1/costumes/{costume_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Costumes"])
def delete_costume(
    costume_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a costume"""
    costume = crud.get_costume(db, costume_id)
    if not costume:
        raise HTTPException(status_code=404, detail="Costume not found")
    
    sprite = crud.get_sprite(db, costume.sprite_id)
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    crud.delete_costume(db, costume_id=costume_id)
    return None


@app.put("/api/v1/sprites/{sprite_id}/costume", response_model=schemas.Sprite, tags=["Costumes"])
def set_active_costume(
    sprite_id: int,
    costume_request: schemas.SetCostumeRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Set active costume for sprite"""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    updated = crud.set_sprite_costume(db, sprite_id, costume_request.costume_id)
    if not updated:
        raise HTTPException(status_code=400, detail="Invalid costume ID")
    
    return updated


@app.post("/api/v1/costumes/{costume_id}/duplicate", response_model=schemas.Costume, tags=["Costumes"])
def duplicate_costume(
    costume_id: int,
    new_name: Optional[str] = None,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Duplicate a costume"""
    costume = crud.get_costume(db, costume_id)
    if not costume:
        raise HTTPException(status_code=404, detail="Costume not found")
    
    sprite = crud.get_sprite(db, costume.sprite_id)
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    duplicated = crud.duplicate_costume(db, costume_id, new_name)
    if not duplicated:
        raise HTTPException(status_code=500, detail="Failed to duplicate costume")
    
    return duplicated

"""
CONTINUATION - Add these endpoints after the costume endpoints in main.py
"""

# ============================================================================
# BACKDROP MANAGEMENT ENDPOINTS
# ============================================================================

@app.post("/api/v1/backdrops", response_model=schemas.Backdrop, status_code=status.HTTP_201_CREATED, tags=["Backdrops"])
def create_backdrop(
    backdrop: schemas.BackdropCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new backdrop"""
    project = crud.get_project(db, backdrop.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.create_backdrop(db=db, backdrop=backdrop)


@app.post("/api/v1/backdrops/upload", response_model=schemas.Backdrop, tags=["Backdrops"])
async def upload_backdrop_image(
    project_id: int,
    name: str,
    file: UploadFile = File(...),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Upload backdrop image file"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Validate file type
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    # Read and process image
    contents = await file.read()
    image_base64 = base64.b64encode(contents).decode('utf-8')
    
    # Get image dimensions
    try:
        img = Image.open(BytesIO(contents))
        width, height = img.size
    except:
        width, height = 480, 360
    
    # Get next backdrop order
    existing_backdrops = crud.get_project_backdrops(db, project_id)
    backdrop_order = len(existing_backdrops)
    
    # Create backdrop
    backdrop_data = schemas.BackdropCreate(
        project_id=project_id,
        name=name,
        image_data=image_base64,
        mime_type=file.content_type,
        width=width,
        height=height,
        backdrop_order=backdrop_order
    )
    
    return crud.create_backdrop(db, backdrop_data)


@app.get("/api/v1/projects/{project_id}/backdrops", response_model=List[schemas.Backdrop], tags=["Backdrops"])
def list_project_backdrops(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get all backdrops for a project"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.get_project_backdrops(db, project_id=project_id)


@app.put("/api/v1/backdrops/{backdrop_id}", response_model=schemas.Backdrop, tags=["Backdrops"])
def update_backdrop(
    backdrop_id: int,
    backdrop_update: schemas.BackdropUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Update a backdrop"""
    backdrop = crud.get_backdrop(db, backdrop_id)
    if not backdrop:
        raise HTTPException(status_code=404, detail="Backdrop not found")
    
    project = crud.get_project(db, backdrop.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.update_backdrop(db, backdrop_id=backdrop_id, backdrop_update=backdrop_update)


@app.delete("/api/v1/backdrops/{backdrop_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Backdrops"])
def delete_backdrop(
    backdrop_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a backdrop"""
    backdrop = crud.get_backdrop(db, backdrop_id)
    if not backdrop:
        raise HTTPException(status_code=404, detail="Backdrop not found")
    
    project = crud.get_project(db, backdrop.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    crud.delete_backdrop(db, backdrop_id=backdrop_id)
    return None


# ============================================================================
# STAGE MANAGEMENT ENDPOINTS
# ============================================================================

@app.get("/api/v1/projects/{project_id}/stage", response_model=schemas.StageSetting, tags=["Stage"])
def get_stage_settings(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get stage settings for a project"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    settings = crud.get_stage_setting(db, project_id)
    if not settings:
        # Create default settings
        settings_data = schemas.StageSettingCreate(project_id=project_id)
        settings = crud.create_stage_setting(db, settings_data)
    
    return settings


@app.put("/api/v1/projects/{project_id}/stage", response_model=schemas.StageSetting, tags=["Stage"])
def update_stage_settings(
    project_id: int,
    settings_update: schemas.StageSettingUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Update stage settings"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.update_stage_setting(db, project_id, settings_update)


@app.put("/api/v1/projects/{project_id}/stage/backdrop", response_model=schemas.StageSetting, tags=["Stage"])
def set_stage_backdrop(
    project_id: int,
    backdrop_request: schemas.SetBackdropRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Set active backdrop for stage"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Verify backdrop belongs to project
    backdrop = crud.get_backdrop(db, backdrop_request.backdrop_id)
    if not backdrop or backdrop.project_id != project_id:
        raise HTTPException(status_code=400, detail="Invalid backdrop ID")
    
    return crud.set_stage_backdrop(db, project_id, backdrop_request.backdrop_id)


@app.get("/api/v1/projects/{project_id}/stage/complete", response_model=schemas.StageComplete, tags=["Stage"])
def get_complete_stage_data(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get complete stage data (settings, sprites, backdrops)"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.get_complete_stage_data(db, project_id)


# ============================================================================
# SPRITE VARIABLE ENDPOINTS
# ============================================================================

@app.post("/api/v1/variables", response_model=schemas.SpriteVariable, status_code=status.HTTP_201_CREATED, tags=["Variables"])
def create_variable(
    variable: schemas.SpriteVariableCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Create a variable (global or sprite-specific)"""
    project = crud.get_project(db, variable.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # If sprite_id provided, verify it belongs to project
    if variable.sprite_id:
        sprite = crud.get_sprite(db, variable.sprite_id)
        if not sprite or sprite.project_id != variable.project_id:
            raise HTTPException(status_code=400, detail="Invalid sprite ID")
    
    return crud.create_variable(db=db, variable=variable)


@app.get("/api/v1/projects/{project_id}/variables", response_model=List[schemas.SpriteVariable], tags=["Variables"])
def list_project_variables(
    project_id: int,
    sprite_id: Optional[int] = Query(None),
    global_only: bool = Query(False),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get variables for a project or sprite"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.get_project_variables(db, project_id, sprite_id, global_only)


@app.get("/api/v1/variables/{variable_id}", response_model=schemas.SpriteVariable, tags=["Variables"])
def get_variable(
    variable_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific variable"""
    variable = crud.get_variable(db, variable_id)
    if not variable:
        raise HTTPException(status_code=404, detail="Variable not found")
    
    project = crud.get_project(db, variable.project_id)
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return variable


@app.put("/api/v1/variables/{variable_id}", response_model=schemas.SpriteVariable, tags=["Variables"])
def update_variable(
    variable_id: int,
    variable_update: schemas.SpriteVariableUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Update a variable"""
    variable = crud.get_variable(db, variable_id)
    if not variable:
        raise HTTPException(status_code=404, detail="Variable not found")
    
    project = crud.get_project(db, variable.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.update_variable(db, variable_id, variable_update)


@app.delete("/api/v1/variables/{variable_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Variables"])
def delete_variable(
    variable_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a variable"""
    variable = crud.get_variable(db, variable_id)
    if not variable:
        raise HTTPException(status_code=404, detail="Variable not found")
    
    project = crud.get_project(db, variable.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    crud.delete_variable(db, variable_id)
    return None


# ============================================================================
# SPRITE LIST ENDPOINTS
# ============================================================================

@app.post("/api/v1/lists", response_model=schemas.SpriteList, status_code=status.HTTP_201_CREATED, tags=["Lists"])
def create_list(
    list_data: schemas.SpriteListCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Create a list (global or sprite-specific)"""
    project = crud.get_project(db, list_data.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # If sprite_id provided, verify it
    if list_data.sprite_id:
        sprite = crud.get_sprite(db, list_data.sprite_id)
        if not sprite or sprite.project_id != list_data.project_id:
            raise HTTPException(status_code=400, detail="Invalid sprite ID")
    
    return crud.create_list(db=db, list_data=list_data)


@app.get("/api/v1/projects/{project_id}/lists", response_model=List[schemas.SpriteList], tags=["Lists"])
def list_project_lists(
    project_id: int,
    sprite_id: Optional[int] = Query(None),
    global_only: bool = Query(False),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get lists for a project or sprite"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.get_project_lists(db, project_id, sprite_id, global_only)


@app.put("/api/v1/lists/{list_id}", response_model=schemas.SpriteList, tags=["Lists"])
def update_list(
    list_id: int,
    list_update: schemas.SpriteListUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Update a list"""
    list_obj = crud.get_list(db, list_id)
    if not list_obj:
        raise HTTPException(status_code=404, detail="List not found")
    
    project = crud.get_project(db, list_obj.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.update_list(db, list_id, list_update)


@app.delete("/api/v1/lists/{list_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Lists"])
def delete_list(
    list_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a list"""
    list_obj = crud.get_list(db, list_id)
    if not list_obj:
        raise HTTPException(status_code=404, detail="List not found")
    
    project = crud.get_project(db, list_obj.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    crud.delete_list(db, list_id)
    return None


# ============================================================================
# LIBRARY ENDPOINTS
# ============================================================================

@app.get("/api/v1/library/sprites", response_model=List[schemas.LibrarySprite], tags=["Library"])
def list_library_sprites(
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get available sprites from library"""
    return crud.get_library_sprites(db, category, search, skip, limit)


@app.get("/api/v1/library/backdrops", response_model=List[schemas.LibraryBackdrop], tags=["Library"])
def list_library_backdrops(
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get available backdrops from library"""
    return crud.get_library_backdrops(db, category, search, skip, limit)


@app.post("/api/v1/projects/{project_id}/library/sprite", response_model=schemas.Sprite, tags=["Library"])
def add_library_sprite_to_project(
    project_id: int,
    library_sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Add a library sprite to project"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Get library sprite
    library_sprite = db.query(models.LibrarySprite).filter(
        models.LibrarySprite.id == library_sprite_id
    ).first()
    
    if not library_sprite:
        raise HTTPException(status_code=404, detail="Library sprite not found")
    
    # Increment download count
    crud.increment_library_download_count(db, library_sprite_id, is_sprite=True)
    
    # Create sprite from library data
    sprite_data = library_sprite.sprite_data
    sprite_create = schemas.SpriteCreate(
        project_id=project_id,
        name=library_sprite.name,
        **{k: v for k, v in sprite_data.items() if k in ['x_position', 'y_position', 'direction', 'size']}
    )
    
    return crud.create_sprite(db, sprite_create)


@app.post("/api/v1/projects/{project_id}/library/backdrop", response_model=schemas.Backdrop, tags=["Library"])
def add_library_backdrop_to_project(
    project_id: int,    
    library_backdrop_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Add a library backdrop to project"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Get library backdrop
    library_backdrop = db.query(models.LibraryBackdrop).filter(
        models.LibraryBackdrop.id == library_backdrop_id
    ).first()
    
    if not library_backdrop:
        raise HTTPException(status_code=404, detail="Library backdrop not found")
    
    # Increment download count
    crud.increment_library_download_count(db, library_backdrop_id, is_sprite=False)
    
    # Create backdrop
    backdrop_create = schemas.BackdropCreate(
        project_id=project_id,
        name=library_backdrop.name,
        image_url=library_backdrop.image_url,
        width=library_backdrop.width,
        height=library_backdrop.height
    )
    
    return crud.create_backdrop(db, backdrop_create)

# ============================================================================
# HEALTH CHECK
# ============================================================================

@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "blockly-backend"}


# ============================================================================
# SPRITE MOTION ENDPOINTS (Motion Blocks)
# ============================================================================

@app.put("/api/v1/sprites/{sprite_id}/motion/move", response_model=schemas.Sprite, tags=["Sprites"])
def move_sprite(
    sprite_id: int,
    steps: schemas.MotionMove,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Move the sprite 'steps' steps in its current direction."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # The actual calculation for new x, y will be in crud.move_sprite
    return crud.move_sprite(db, sprite_id=sprite_id, steps=steps.steps)


@app.put("/api/v1/sprites/{sprite_id}/motion/turn_right", response_model=schemas.Sprite, tags=["Sprites"])
def turn_right_sprite(
    sprite_id: int,
    degrees: schemas.MotionTurn,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Turn the sprite right (clockwise) by 'degrees'."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.turn_sprite(db, sprite_id=sprite_id, degrees=degrees.degrees, clockwise=True)


@app.put("/api/v1/sprites/{sprite_id}/motion/turn_left", response_model=schemas.Sprite, tags=["Sprites"])
def turn_left_sprite(
    sprite_id: int,
    degrees: schemas.MotionTurn,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Turn the sprite left (counter-clockwise) by 'degrees'."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return crud.turn_sprite(db, sprite_id=sprite_id, degrees=degrees.degrees, clockwise=False)


@app.put("/api/v1/sprites/{sprite_id}/motion/go_to", response_model=schemas.Sprite, tags=["Sprites"])
def go_to_position(
    sprite_id: int,
    # CHANGE: Use a single payload model
    goto_data: schemas.MotionGoToPayload, 
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Go to a specific x/y, random position, or target object (e.g., mouse-pointer)."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return crud.go_to_position(db, sprite_id=sprite_id, target=goto_data.target, x=goto_data.x, y=goto_data.y)


@app.put("/api/v1/sprites/{sprite_id}/motion/glide", response_model=schemas.Sprite, tags=["Sprites"])
def glide_to_position(
    sprite_id: int,
    glide_data: schemas.MotionGlide,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Glide to a specific position over a given duration. (The actual glide animation is client-side)."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # For a real-time system, this would trigger an event/animation. 
    # Here, it just updates the position instantly after the 'glide' duration.
    return crud.glide_to_position(db, sprite_id=sprite_id, secs=glide_data.secs, target=glide_data.target, x=glide_data.x, y=glide_data.y)


@app.put("/api/v1/sprites/{sprite_id}/motion/set_direction", response_model=schemas.Sprite, tags=["Sprites"])
def point_in_direction(
    sprite_id: int,
    direction_data: schemas.MotionPointDirection,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Set the sprite's direction (0-360 degrees)."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_direction(db, sprite_id=sprite_id, direction=direction_data.direction)

@app.put("/api/v1/sprites/{sprite_id}/motion/point_towards", response_model=schemas.Sprite, tags=["Sprites"])
def point_towards_target(
    sprite_id: int,
    # CHANGE THIS LINE: Use the comprehensive payload model
    point_data: schemas.MotionPointTowardsPayload, 
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Point the sprite towards a target (e.g., mouse-pointer or another sprite ID)."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Pass the fields from the payload object to the CRUD function
    return crud.point_sprite_towards(
        db, 
        sprite_id=sprite_id, 
        target=point_data.target, # target field from the payload
        x=point_data.x, 
        y=point_data.y
    )

# @app.put("/api/v1/sprites/{sprite_id}/motion/point_towards", response_model=schemas.Sprite, tags=["Sprites"])
# def point_towards_target(
#     sprite_id: int,
#     point_data: schemas.MotionPointTowardsPayload,
#     target: schemas.MotionPointTowardsTarget,
#     current_user: models.User = Depends(auth.get_current_user),
#     db: Session = Depends(get_db)
# ):
#     """Point the sprite towards a target (e.g., mouse-pointer or another sprite ID)."""
#     sprite = crud.get_sprite(db, sprite_id)
#     if not sprite:
#         raise HTTPException(status_code=404, detail="Sprite not found")
#     project = crud.get_project(db, sprite.project_id)
#     if project.user_id != current_user.id:
#         raise HTTPException(status_code=403, detail="Not authorized")

#     # The actual calculation (atan2) for the new direction will be in crud.point_towards
#     return crud.point_sprite_towards(db, sprite_id=sprite_id, target=point_data.target, x=point_data.x, y=point_data.y)


@app.put("/api/v1/sprites/{sprite_id}/motion/change_x", response_model=schemas.Sprite, tags=["Sprites"])
def change_x_by(
    sprite_id: int,
    change_x: schemas.MotionChangePosition,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Change the sprite's x position by an amount."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return crud.change_sprite_x(db, sprite_id=sprite_id, change=change_x.change)


@app.put("/api/v1/sprites/{sprite_id}/motion/set_x", response_model=schemas.Sprite, tags=["Sprites"])
def set_x_to(
    sprite_id: int,
    set_x: schemas.MotionSetPosition,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Set the sprite's x position to a specific value."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_x(db, sprite_id=sprite_id, value=set_x.value)


@app.put("/api/v1/sprites/{sprite_id}/motion/change_y", response_model=schemas.Sprite, tags=["Sprites"])
def change_y_by(
    sprite_id: int,
    change_y: schemas.MotionChangePosition,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Change the sprite's y position by an amount."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return crud.change_sprite_y(db, sprite_id=sprite_id, change=change_y.change)


@app.put("/api/v1/sprites/{sprite_id}/motion/set_y", response_model=schemas.Sprite, tags=["Sprites"])
def set_y_to(
    sprite_id: int,
    set_y: schemas.MotionSetPosition,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Set the sprite's y position to a specific value."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_y(db, sprite_id=sprite_id, value=set_y.value)


@app.put("/api/v1/sprites/{sprite_id}/motion/if_on_edge_bounce", response_model=schemas.Sprite, tags=["Sprites"])
def if_on_edge_bounce(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """If the sprite is touching the edge of the stage, reverse its direction."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # The actual check and direction update is in crud.if_on_edge_bounce
    return crud.if_on_edge_bounce(db, sprite_id=sprite_id)


@app.put("/api/v1/sprites/{sprite_id}/motion/set_rotation_style", response_model=schemas.Sprite, tags=["Sprites"])
def set_rotation_style(
    sprite_id: int,
    style: schemas.MotionSetRotationStyle,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Set the sprite's rotation style (all around, left-right, or don't rotate)."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_rotation_style(db, sprite_id=sprite_id, rotation_style=style.rotation_style)


@app.get("/api/v1/sprites/{sprite_id}/motion/get_x", response_model=schemas.MotionPositionValue, tags=["Sprites"])
def get_x_position(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Reporter block: Get the sprite's current X position."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    # Allow read access if project is public
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return {"value": sprite.x_position}

@app.get("/api/v1/sprites/{sprite_id}/motion/get_y", response_model=schemas.MotionPositionValue, tags=["Sprites"])
def get_y_position(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Reporter block: Get the sprite's current Y position."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")

    return {"value": sprite.y_position}

@app.get("/api/v1/sprites/{sprite_id}/motion/get_direction", response_model=schemas.MotionPositionValue, tags=["Sprites"])
def get_direction(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Reporter block: Get the sprite's current direction."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite:
        raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")

    return {"value": sprite.direction}

# ============================================================================
#LOOKS BLOCK ENDPOINT
# ============================================================================


@app.put("/api/v1/sprites/{sprite_id}/looks/say", response_model=schemas.Sprite, tags=["Looks"])
def say_message(
    sprite_id: int,
    say_data: schemas.LookSayThink,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Say a message for a duration or indefinitely."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_message(db, sprite_id=sprite_id, message=say_data.message, action=schemas.LookMessageAction.SAY, secs=say_data.secs)

@app.put("/api/v1/sprites/{sprite_id}/looks/think", response_model=schemas.Sprite, tags=["Looks"])
def think_message(
    sprite_id: int,
    think_data: schemas.LookSayThink,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Think a message for a duration or indefinitely."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_message(db, sprite_id=sprite_id, message=think_data.message, action=schemas.LookMessageAction.THINK, secs=think_data.secs)

@app.put("/api/v1/sprites/{sprite_id}/looks/switch_costume", response_model=schemas.Sprite, tags=["Looks"])
def switch_costume(
    sprite_id: int,
    # CHANGE THIS LINE: Replace MotionPointTowardsTarget with the new schema
    costume_data: schemas.LookSwitchCostumePayload, 
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Switch the sprite's current costume to a named costume."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    # The rest of the logic is now correct:
    return crud.switch_sprite_costume(db, sprite_id=sprite_id, costume_name=costume_data.target)

# @app.put("/api/v1/sprites/{sprite_id}/looks/switch_costume", response_model=schemas.Sprite, tags=["Looks"])
# def switch_costume(
#     sprite_id: int,
#     costume_data: schemas.MotionPointTowardsTarget, # Reusing a simple string payload model if available
#     current_user: models.User = Depends(auth.get_current_user),
    
#     db: Session = Depends(get_db)
# ):
#     """Switch the sprite's current costume to a named costume."""
#     sprite = crud.get_sprite(db, sprite_id)
#     if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
#     project = crud.get_project(db, sprite.project_id)
#     if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

#     return crud.switch_sprite_costume(db, sprite_id=sprite_id, costume_name=costume_data.target)

@app.put("/api/v1/sprites/{sprite_id}/looks/next_costume", response_model=schemas.Sprite, tags=["Looks"])
def next_costume(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Switch to the next costume in the list."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.switch_sprite_costume(db, sprite_id=sprite_id, costume_name=None) 


@app.put("/api/v1/sprites/{sprite_id}/looks/change_size", response_model=schemas.Sprite, tags=["Looks"])
def change_size(
    sprite_id: int,
    size_data: schemas.LookChangeSize,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Change the sprite's size by an amount (percentage)."""
    # ... authorization checks ...
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.change_sprite_size(db, sprite_id=sprite_id, change=size_data.change)


@app.put("/api/v1/sprites/{sprite_id}/looks/set_size", response_model=schemas.Sprite, tags=["Looks"])
def set_size(
    sprite_id: int,
    size_data: schemas.LookSetSize,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Set the sprite's size to a percentage."""
    # ... authorization checks ...
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_size(db, sprite_id=sprite_id, percent=size_data.percent)


# --- Backdrop Blocks ---
@app.put(
    "/api/v1/projects/{project_id}/switch-backdrop/{backdrop_id}",
    response_model=schemas.Backdrop,  # make sure this matches the return type
    tags=["Backdrops"]
)
def switch_backdrop_by_id(
    project_id: int,
    backdrop_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Switch the project's active backdrop to the given backdrop_id"""
    
    # Check project exists
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Check user authorization
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    # Switch backdrop
    updated_backdrop = crud.switch_project_backdrop(db, project_id, target_backdrop_id=backdrop_id)
    if not updated_backdrop:
        raise HTTPException(status_code=404, detail="Backdrop not found for this project")
        
    return updated_backdrop


@app.put("/api/v1/projects/{project_id}/next-backdrop", response_model=schemas.Backdrop, tags=["Backdrops"])
def next_backdrop(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Switch to the next backdrop for the project"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    next_backdrop = crud.next_project_backdrop(db, project_id)
    if not next_backdrop:
        raise HTTPException(status_code=400, detail="No backdrops found to switch to")
                        
    return next_backdrop


@app.put("/api/v1/sprites/{sprite_id}/looks/change_effect", response_model=schemas.Sprite, tags=["Looks"])
def change_effect(
    sprite_id: int,
    effect_data: schemas.LookChangeEffect,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Change a specific graphic effect by an amount."""
    # ... authorization checks ...
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    # The CRUD function handles both change and set, needing context.
    # Set db.info flag to signal 'change' operation to crud function logic
    db.info['change_effect'] = True 
    result = crud.set_graphic_effect(db, sprite_id=sprite_id, effect=effect_data.effect, value=effect_data.change)
    db.info['change_effect'] = False # Clear flag
    return result


@app.put("/api/v1/sprites/{sprite_id}/looks/set_effect", response_model=schemas.Sprite, tags=["Looks"])
def set_effect(
    sprite_id: int,
    effect_data: schemas.LookSetEffect,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Set a specific graphic effect to a specific value."""
    # ... authorization checks ...
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_graphic_effect(db, sprite_id=sprite_id, effect=effect_data.effect, value=effect_data.value)


@app.put("/api/v1/sprites/{sprite_id}/looks/clear_effects", response_model=schemas.Sprite, tags=["Looks"])
def clear_effects(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Clear all graphic effects."""
    # ... authorization checks ...
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.clear_graphic_effects(db, sprite_id=sprite_id)


@app.put("/api/v1/sprites/{sprite_id}/looks/show", response_model=schemas.Sprite, tags=["Looks"])
def show_sprite(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Show the sprite."""
    # ... authorization checks ...
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_visibility(db, sprite_id=sprite_id, is_visible=True)


@app.put("/api/v1/sprites/{sprite_id}/looks/hide", response_model=schemas.Sprite, tags=["Looks"])
def hide_sprite(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Hide the sprite."""
    # ... authorization checks ...
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_visibility(db, sprite_id=sprite_id, is_visible=False)


@app.put("/api/v1/sprites/{sprite_id}/looks/go_to_layer", response_model=schemas.Sprite, tags=["Looks"])
def go_to_layer(
    sprite_id: int,
    layer_data: schemas.LookGoToLayer,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Go to the front or back layer."""
    # ... authorization checks ...
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.set_sprite_layer(db, sprite_id=sprite_id, layer=layer_data.layer)


@app.put("/api/v1/sprites/{sprite_id}/looks/change_layer", response_model=schemas.Sprite, tags=["Looks"])
def change_layer(
    sprite_id: int,
    layer_data: schemas.LookChangeLayer,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Go forward or backward by a number of layers."""
    # ... authorization checks ...
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id: raise HTTPException(status_code=403, detail="Not authorized")

    return crud.change_sprite_layer(db, sprite_id=sprite_id, forward_layers=layer_data.forward_layers)


# --- Looks Reporter Endpoints (GET) ---

@app.get("/api/v1/sprites/{sprite_id}/looks/get_costume", response_model=schemas.LookReporterValue, tags=["Looks"])
def get_costume_number(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Reporter block: Get the sprite's current costume number."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id and not project.is_public: raise HTTPException(status_code=403, detail="Not authorized")
    
    # Assuming sprite.current_costume_id holds the number or can be easily looked up
    return {"value": sprite.current_costume_id or 1.0}


@app.get("/api/v1/sprites/{sprite_id}/looks/get_size", response_model=schemas.LookReporterValue, tags=["Looks"])
def get_size(
    sprite_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Reporter block: Get the sprite's current size (percentage)."""
    sprite = crud.get_sprite(db, sprite_id)
    if not sprite: raise HTTPException(status_code=404, detail="Sprite not found")
    project = crud.get_project(db, sprite.project_id)
    if project.user_id != current_user.id and not project.is_public: raise HTTPException(status_code=403, detail="Not authorized")

    return {"value": sprite.size}

# ============================================================================
# EVENT MESSAGING ENDPOINTS
# ============================================================================

@app.post("/api/v1/projects/{project_id}/messages", response_model=schemas.Message, status_code=status.HTTP_201_CREATED, tags=["Events"])
def create_project_message(
    project_id: int,
    message: schemas.MessageCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new named message (e.g., 'message1') for use in broadcast blocks"""
    if message.project_id != project_id:
        raise HTTPException(status_code=400, detail="Project ID mismatch")

    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    return crud.create_message(db, message=message)

@app.get("/api/v1/projects/{project_id}/messages", response_model=List[schemas.Message], tags=["Events"])
def list_project_messages(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Get all predefined messages for a project"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    # Check access rights (allowing public access if project is public)
    if project.user_id != current_user.id and not project.is_public:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    return crud.get_project_messages(db, project_id=project_id)


# ============================================================================
# EVENT EXECUTION BLOCKS
# ============================================================================

@app.post("/api/v1/projects/{project_id}/broadcast", tags=["Events"])
def broadcast_message(
    project_id: int,
    request: schemas.BroadcastRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Block: broadcast [message1] OR broadcast [message1] and wait"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    # Authorization check: only the owner/editor should initiate backend code events
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to run/modify this project")
    
    # 1. Log the broadcast event in the database
    log = crud.log_broadcast(db, project_id, request.message_name, request.wait, current_user.id)

    # 2. Key Action: Signal the client (frontend) interpreter
    # In a real-time system (using WebSockets/SSE), this API would trigger a 
    # message to all connected clients viewing this project.
    
    # Placeholder response to signal success
    action = "broadcast and wait" if request.wait else "broadcast"
    return {
        "message": f"'{request.message_name}' {action} initiated.",
        "log_id": log.id,
        "waits_for_completion": request.wait
    }


# ============================================================================
# EVENT LISTENERS (Simulated Triggers)
# ============================================================================

# NOTE: The "when [flag] clicked", "when [key] pressed", "when stage clicked", 
# "when backdrop switches", and "when I receive [message]" blocks are typically 
# **listeners** handled by the client-side JavaScript interpreter. 

# However, we can create API endpoints to signal these events, especially for 
# remote control or testing purposes, which the client interpreter listens to.

@app.post("/api/v1/projects/{project_id}/trigger-event/{event_name}", tags=["Events"])
def trigger_system_event(
    project_id: int,
    event_name: str, # e.g., "green_flag", "key_space", "stage_click", "loudness_high"
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Simulates a system event trigger (like Green Flag Clicked) 
    that the client-side interpreter will pick up and execute.
    """
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    # In a real application, this would trigger a WebSocket message to the client.
    return {"message": f"Event '{event_name}' signaled for project {project_id}"}


# ============================================================================
# SENSING EVENT ENDPOINTS (Loudness, Timer, etc.)
# ============================================================================

@app.post("/api/v1/sensor-data", status_code=status.HTTP_202_ACCEPTED, tags=["Sensing", "Events"])
def report_sensor_data(
    report: schemas.SensorDataReport,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Handles real-time sensor data reports from the client (e.g., loudness, timer).
    The client interpreter uses this data to evaluate 'when loudness > 10' blocks.
    """
    project = crud.get_project(db, report.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    # Check if the user is authorized to run this project (or is the owner)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to run project scripts")
    
    # NOTE: In a production environment, this data would likely be logged 
    # to a fast NoSQL store or handled via WebSockets, not SQLAlchemy.
    
    # Placeholder: The backend acknowledges the report.
    # The client (interpreter) is responsible for running the 'when loudness > X' script 
    # if the condition (report.value > X) is met.
    
    return {
        "message": f"Sensor data '{report.sensor_name}' reported with value {report.value}",
        "project_id": report.project_id
    }


# ============================================================================
# SOUND ASSET ENDPOINTS
# ============================================================================

@app.post("/api/v1/projects/{project_id}/sounds", response_model=schemas.Sound, status_code=status.HTTP_201_CREATED, tags=["Sound"])
def create_project_sound(
    project_id: int,
    sound: schemas.SoundCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new sound asset for the project (or stage)"""
    if sound.project_id != project_id:
        raise HTTPException(status_code=400, detail="Project ID mismatch")

    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    return crud.create_sound(db, sound=sound)


# ============================================================================
# SOUND EXECUTION BLOCKS
# ============================================================================

@app.post("/api/v1/projects/{project_id}/play-sound/{sound_name}", tags=["Sound"])
def play_sound_until_done(
    project_id: int,
    sound_name: str,
    until_done: bool = Query(True, description="If true, simulates 'play sound until done'"),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Block: play sound [Name] until done"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to run scripts")
        
    sound = crud.get_sound_by_name(db, project_id, sound_name)
    if not sound:
        raise HTTPException(status_code=404, detail=f"Sound '{sound_name}' not found in project")
        
    # NOTE: Sound playback is purely a CLIENT-SIDE instruction. 
    # The backend only validates the sound exists and signals the instruction.
    
    action = "play sound until done" if until_done else "start sound"
    return {
        "message": f"Instruction sent: {action} '{sound_name}' (Asset ID: {sound.asset_id})",
        "sound_id": sound.id,
        "wait": until_done
    }

@app.post("/api/v1/projects/{project_id}/stop-all-sounds", tags=["Sound"])
def stop_all_sounds(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Block: stop all sounds"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to run scripts")

    # Instruction sent to client interpreter
    return {"message": "Instruction sent: stop all sounds"}


# ============================================================================
# SOUND EFFECT AND VOLUME BLOCKS
# ============================================================================

# --- Volume Blocks ---

@app.put("/api/v1/projects/{project_id}/change-volume", response_model=schemas.Project, tags=["Sound"])
def change_volume_by(
    project_id: int,
    change_by: float = Query(..., description="Amount to change global volume by (e.g., -10)"),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Block: change volume by [-10]"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    updated_project = crud.change_global_volume(db, project_id, change_by)
    if not updated_project:
        raise HTTPException(status_code=500, detail="Failed to change volume")
        
    return updated_project

@app.put("/api/v1/projects/{project_id}/set-volume", response_model=schemas.Project, tags=["Sound"])
def set_volume_to(
    project_id: int,
    volume_update: schemas.VolumeUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Block: set volume to [100] %"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    updated_project = crud.update_global_volume(db, project_id, volume_update.volume)
    if not updated_project:
        raise HTTPException(status_code=500, detail="Failed to set volume")
        
    return updated_project

# --- Sound Effects Blocks (e.g., Pitch) ---

@app.put("/api/v1/projects/{project_id}/change-sound-effect", response_model=schemas.Project, tags=["Sound"])
def change_sound_effect(
    project_id: int,
    effect_change: schemas.SoundEffectChange,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Block: change [pitch] effect by [10]"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    updated_project = crud.change_global_sound_effect(db, project_id, effect_change.effect, effect_change.value)
    if not updated_project:
        raise HTTPException(status_code=500, detail="Failed to change sound effect")
        
    return updated_project

@app.put("/api/v1/projects/{project_id}/set-sound-effect", response_model=schemas.Project, tags=["Sound"])
def set_sound_effect(
    project_id: int,
    effect_set: schemas.SoundEffectSet,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Block: set [pitch] effect to [100]"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    updated_project = crud.set_global_sound_effect(db, project_id, effect_set.effect, effect_set.value)
    if not updated_project:
        raise HTTPException(status_code=500, detail="Failed to set sound effect")
        
    return updated_project


@app.put("/api/v1/projects/{project_id}/clear-sound-effects", response_model=schemas.Project, tags=["Sound"])
def clear_sound_effects(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Block: clear sound effects"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    updated_project = crud.clear_global_sound_effects(db, project_id)
    if not updated_project:
        raise HTTPException(status_code=500, detail="Failed to clear sound effects")
        
    return updated_project

# --- Reporter Block ---

@app.get("/api/v1/projects/{project_id}/volume-info", tags=["Sound"])
def get_volume_info(
    project_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """Reporter: (volume)"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    return {"volume": project.global_volume}


# ============================================================================
# ARDUINO ENDPOINTS
# ============================================================================
# Utility function to send commands to Arduino (placeholder)
# main.py (Arduino Endpoints)


# ============================================================================ 
# CREATE NEW HARDWARE (Arduino UNO, ESP32, etc.)
# ============================================================================
@app.post("/api/v1/hardware/arduino", response_model=schemas.HardwareResponse)
def create_hardware(hardware: schemas.HardwareCreate, db: Session = Depends(get_db), current_user: models.User = Depends(auth.get_current_user)):
    device = crud.create_hardware_device(db=db, hardware=hardware, user_id=current_user.id)
    try:
        crud.upload_arduino_sketch(device)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return device

@app.get("/api/v1/hardware", response_model=List[schemas.HardwareResponse])
def list_user_hardware(db: Session = Depends(get_db), current_user: models.User = Depends(auth.get_current_user)):
    """List all hardware for logged-in user"""
    return crud.get_user_hardware(db=db, user_id=current_user.id)


# ============================================================================ 
# DIGITAL PIN CONTROL
# ============================================================================
@app.put("/api/v1/hardware/arduino/{device_id}/digital/{pin}", response_model=schemas.HardwareResponse)
def set_digital_pin(
    device_id: int,
    pin: int,
    pin_data: schemas.ArduinoSetDigitalPin,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    device = crud.get_hardware_device(db, device_id)
    if not device or device.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    value = 1 if pin_data.value == schemas.ArduinoDigitalValue.HIGH else 0
    return crud.digital_write(db, device_id, pin, value)


# ============================================================================ 
# PWM PIN CONTROL
# ============================================================================
@app.put("/api/v1/hardware/arduino/{device_id}/pwm/{pin}", response_model=schemas.HardwareResponse)
def set_pwm_pin(
    device_id: int,
    pin: int,
    pin_data: schemas.ArduinoSetPWMPin,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    device = crud.get_hardware_device(db, device_id)
    if not device or device.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return crud.update_arduino_pin_state(db, device_id, pin, float(pin_data.value), "PWM")


# ============================================================================ 
# TONE CONTROL
# ============================================================================
@app.post("/api/v1/hardware/arduino/{device_id}/tone", response_model=schemas.HardwareResponse)
def play_tone(
    device_id: int,
    tone_data: schemas.ArduinoPlayTone,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    device = crud.get_hardware_device(db, device_id)
    if not device or device.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    return crud.update_arduino_pin_state(db, device_id, tone_data.pin, 1.0, "TONE")

@app.get("/arduino/{device_id}/digital/{pin}")
def read_digital(device_id: int, pin: int, db: Session = Depends(get_db)):
    try:
        state = crud.read_digital_pin(db, device_id, pin)
        return {
            "pin": pin,
            "value": state["value"],
            "mode": state["mode"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Correct:



def new_func(blocks):
    # Convert list of Pydantic models to list of dicts
    return [b.dict() for b in blocks]

@app.post("/api/v1/arduino/code-preview")
def code_preview(blocks: List[BlockSchema]):
    # ✅ Convert Pydantic models to plain dicts
    blocks_dict = new_func(blocks)

    # ✅ Pass only data (blocks_dict) to generator
    code = generate_arduino_code(blocks_dict)

    # Return generated Arduino code
    return {"code": code}

@app.post("/api/v1/arduino/upload")
def upload_arduino(blocks: List[BlockSchema], db=Depends(get_db)):
    from services.arduino_uploader import upload_code

    blocks_dict = new_func(blocks)
    code = generate_arduino_code(blocks_dict)

    result = upload_code(blocks_dict, code)  # function handles port detection & compilation
    return result

# ================================
# Analog Pins
# ================================
@app.put("/arduino/{device_id}/analog")
def write_analog(device_id: int, data: schemas.AnalogPinRequest, db: Session = Depends(get_db)):
    device = crud.set_arduino_analog_value(db, device_id, data.pin, data.value)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return {"pin": data.pin, "value": data.value, "mode": "INPUT"}

@app.get("/arduino/{device_id}/analog/{pin}")
def read_analog(device_id: int, pin: str, db: Session = Depends(get_db)):
    value = crud.get_arduino_analog_value(db, device_id, pin)
    if not value:
        raise HTTPException(status_code=404, detail="Pin not found or device not connected")
    return {"pin": pin, "value": value["value"], "mode": value["mode"]}

# ================================
# Timer
# ================================
@app.put("/arduino/{device_id}/timer/reset")
def reset_timer(device_id: int, db: Session = Depends(get_db)):
    device = crud.reset_arduino_timer(db, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return {"device_id": device_id, "last_connected_at": device.last_connected_at.isoformat()}

@app.get("/arduino/{device_id}/timer")
def read_timer(device_id: int, db: Session = Depends(get_db)):
    ms = crud.get_arduino_timer(db, device_id)
    return {"device_id": device_id, "elapsed_ms": ms}

# -----------------------------
# Utility Endpoints
# -----------------------------
@app.post("/api/v1/utils/map", response_model=float)
def map_value(
    map_data: schemas.ArduinoMapValue,
    current_user: models.User = Depends(auth.get_current_user)
):
    if map_data.from_high == map_data.from_low:
        return 0.0
    return (map_data.value - map_data.from_low) * (map_data.to_high - map_data.to_low) / (map_data.from_high - map_data.from_low) + map_data.to_low

@app.post("/api/v1/utils/cast", response_model=Any)
def cast_value(
    cast_data: schemas.ArduinoCastValue,
    current_user: models.User = Depends(auth.get_current_user)
):
    try:
        if cast_data.type == "integer":
            return int(float(cast_data.value))
        elif cast_data.type == "float":
            return float(cast_data.value)
        elif cast_data.type == "string":
            return str(cast_data.value)
        else:
            return cast_data.value
    except:
        return 0

# -----------------------------
# Run app
# -----------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)