import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk
import os
from datetime import datetime
import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, Alignment
from openpyxl.drawing.image import Image as XLImage
import threading
import queue
import io

class GradientButton(tk.Canvas):
    """Custom gradient button with modern styling"""
    def __init__(self, parent, text, command=None, **kwargs):
        height = kwargs.pop('height', 48)  # Optimal height
        width = kwargs.pop('width', 300)   # Wider width
        super().__init__(parent, height=height, width=width, **kwargs)
        
        self.colors = {
            'normal': ('#0575E6', '#00F260'),  # Blue to Green gradient
            'hover': ('#0789FF', '#26FF7A'),   # Brighter Blue to Green
            'pressed': ('#045CB7', '#00C24D'), # Darker Blue to Green
            'disabled': ('#6B7280', '#9CA3AF')  # Modern gray gradient
        }
        
        self.command = command
        self.text = text
        self.enabled = True
        
        # Create gradient background
        self.normal_bg = self._create_gradient(self.colors['normal'])
        self.hover_bg = self._create_gradient(self.colors['hover'])
        self.pressed_bg = self._create_gradient(self.colors['pressed'])
        self.disabled_bg = self._create_gradient(self.colors['disabled'])
        
        # Initial setup
        self.configure(highlightthickness=0, bd=0)
        
        # Create button background first (at the bottom layer)
        self.create_image(0, 0, image=self.normal_bg, anchor='nw', tags='bg')
        
        # Create icon and text with better positioning
        icon = text.split()[0] if text.split() else ""
        label = ' '.join(text.split()[1:]) if text.split() else text
        
        # Center both icon and text with better spacing
        if icon:
            # Create text shadow for depth
            self.create_text(width//2 - 60 + 1, height//2 + 1,
                           text=icon,
                           fill='#333333',
                           font=('Segoe UI', 22),
                           tags='icon_shadow')
            self.create_text(width//2 - 60, height//2,
                           text=icon,
                           fill='white',
                           font=('Segoe UI', 22),
                           tags='icon')
            
            # Text shadow
            self.create_text(width//2 + 15 + 1, height//2 + 1,
                           text=label,
                           fill='#333333',
                           font=('Segoe UI', 13, 'bold'),
                           tags='text_shadow')
            self.create_text(width//2 + 15, height//2,
                           text=label,
                           fill='white',
                           font=('Segoe UI', 13, 'bold'),
                           tags='text')
        else:
            # Text shadow for single text
            self.create_text(width//2 + 1, height//2 + 1,
                           text=label,
                           fill='#333333',
                           font=('Segoe UI', 13, 'bold'),
                           tags='text_shadow')
            self.create_text(width//2, height//2,
                           text=label,
                           fill='white',
                           font=('Segoe UI', 13, 'bold'),
                           tags='text')
        
        # Add shine effect
        shine_gradient = self._create_shine_effect(width, height)
        self.create_image(0, 0, image=shine_gradient, anchor='nw', tags='shine')
        self.shine_gradient = shine_gradient  # Keep reference
        
        # Bind events
        self.bind('<Enter>', self._on_enter)
        self.bind('<Leave>', self._on_leave)
        self.bind('<Button-1>', self._on_press)
        self.bind('<ButtonRelease-1>', self._on_release)
        
    def _create_gradient(self, colors):
        """Create a horizontal gradient between two colors with improved smoothing"""
        width = self.winfo_reqwidth()
        height = self.winfo_reqheight()
        
        gradient = Image.new('RGBA', (width, height), color=0)
        
        # Create smoother gradient with more color stops
        for x in range(width):
            factor = x / width
            # Add a slight curve to the gradient
            factor = factor ** 0.9  # Adjust power for gradient curve
            
            r = int(np.interp(factor, [0, 1], [int(colors[0][1:3], 16), int(colors[1][1:3], 16)]))
            g = int(np.interp(factor, [0, 1], [int(colors[0][3:5], 16), int(colors[1][3:5], 16)]))
            b = int(np.interp(factor, [0, 1], [int(colors[0][5:7], 16), int(colors[1][5:7], 16)]))
            
            for y in range(height):
                # Add subtle vertical gradient
                v_factor = 1 - (y / height) * 0.1
                gradient.putpixel((x, y), (
                    int(r * v_factor),
                    int(g * v_factor),
                    int(b * v_factor),
                    255
                ))
        
        # Add rounded corners with anti-aliasing
        mask = Image.new('L', (width, height), 0)
        radius = 24  # Slightly rounded corners
        
        # Create anti-aliased corners
        for x in range(width):
            for y in range(height):
                # Calculate distance from corners
                dx = min(x, width - 1 - x)
                dy = min(y, height - 1 - y)
                
                if dx < radius and dy < radius:
                    distance = ((radius - dx) ** 2 + (radius - dy) ** 2) ** 0.5
                    alpha = int(max(0, min(255, (radius - distance) * 255 / radius)))
                    mask.putpixel((x, y), alpha)
                else:
                    mask.putpixel((x, y), 255)
        
        gradient.putalpha(mask)
        return ImageTk.PhotoImage(gradient)
        
    def _create_shine_effect(self, width, height):
        """Create a subtle shine effect for the button"""
        shine = Image.new('RGBA', (width, height), color=(255, 255, 255, 0))
        
        # Create a more sophisticated shine effect
        for y in range(height):
            # Create two shine gradients
            if y < height * 0.4:  # Top shine
                alpha = int(max(0, min(30, 30 - (y / (height * 0.4)) * 60)))
            elif y > height * 0.6:  # Bottom shine
                alpha = int(max(0, min(10, ((y - height * 0.6) / (height * 0.4)) * 20)))
            else:
                alpha = 0
                
            for x in range(width):
                # Add horizontal variation
                h_factor = 1 - abs((x / width) - 0.5) * 0.5
                pixel_alpha = int(alpha * h_factor)
                shine.putpixel((x, y), (255, 255, 255, pixel_alpha))
        
        return ImageTk.PhotoImage(shine)
        
    def _on_enter(self, e):
        if self.enabled:
            self.itemconfig('bg', image=self.hover_bg)
            # Scale up slightly
            self.scale('all', self.winfo_width()/2, self.winfo_height()/2, 1.02, 1.02)
        
    def _on_leave(self, e):
        if self.enabled:
            self.itemconfig('bg', image=self.normal_bg)
            # Reset scale
            self.scale('all', self.winfo_width()/2, self.winfo_height()/2, 1/1.02, 1/1.02)
        
    def _on_press(self, e):
        if self.enabled:
            self.itemconfig('bg', image=self.pressed_bg)
            # Scale down slightly
            self.scale('all', self.winfo_width()/2, self.winfo_height()/2, 0.98, 0.98)
        
    def _on_release(self, e):
        if self.enabled:
            self.itemconfig('bg', image=self.normal_bg)
            # Reset scale
            self.scale('all', self.winfo_width()/2, self.winfo_height()/2, 1/0.98, 1/0.98)
            if self.command:
                self.command()
                
    def enable(self):
        """Enable the button"""
        self.enabled = True
        self.itemconfig('bg', image=self.normal_bg)
        
    def disable(self):
        """Disable the button"""
        self.enabled = False
        self.itemconfig('bg', image=self.disabled_bg)

class OMRScannerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("OMR Scanner")
        self.root.geometry("1200x800")
        
        # Set modern color scheme
        self.colors = {
            'bg': '#1A1A2E',  # Dark blue background
            'fg': '#FFFFFF',   # White text
            'accent1': '#4568DC',  # Primary accent
            'accent2': '#B06AB3',  # Secondary accent
            'success': '#4CAF50',  # Green
            'error': '#F44336',    # Red
            'warning': '#FFC107'   # Amber
        }
        
        self.root.configure(bg=self.colors['bg'])
        
        # Initialize scanner properties
        self.answer_key = [0, 2, 0, 3, 3]  # B, C, A, D, E
        self.questions = 5
        self.choices = 5
        self.webcam = None
        self.last_marked_answers = None
        self.last_score = 0
        self.last_frame = None
        self.current_s_no = 0
        
        # Threading related
        self.camera_running = False
        self.frame_queue = queue.Queue(maxsize=1)
        
        self.setup_styles()
        self.create_gui()
        self.initialize_camera()
        
        # Bind keyboard shortcuts
        self.root.bind('<s>', lambda e: self.save_current_results())
        self.root.bind('<S>', lambda e: self.save_current_results())
        self.root.bind('<Escape>', lambda e: self.on_closing())
        
    def setup_styles(self):
        """Setup custom ttk styles"""
        style = ttk.Style()
        
        # Configure main styles
        style.configure('Main.TFrame', background=self.colors['bg'])
        style.configure('Card.TFrame', background=self.colors['bg'])
        
        # Label styles
        style.configure('Title.TLabel',
                       background=self.colors['bg'],
                       foreground=self.colors['fg'],
                       font=('Helvetica', 24, 'bold'))
                       
        style.configure('Subtitle.TLabel',
                       background=self.colors['bg'],
                       foreground=self.colors['fg'],
                       font=('Helvetica', 16))
                       
        style.configure('Score.TLabel',
                       background=self.colors['bg'],
                       foreground=self.colors['accent1'],
                       font=('Helvetica', 36, 'bold'))
        
    def create_gui(self):
        # Main container with padding
        main_container = ttk.Frame(self.root, style='Main.TFrame')
        main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Title
        title_frame = ttk.Frame(main_container, style='Main.TFrame')
        title_frame.pack(fill=tk.X, pady=(0, 20))
        
        title = ttk.Label(title_frame, text="OMR Scanner", style='Title.TLabel')
        title.pack(side=tk.LEFT)
        
        # Main content area
        content = ttk.Frame(main_container, style='Main.TFrame')
        content.pack(fill=tk.BOTH, expand=True)
        
        # Camera view (left side)
        self.left_frame = ttk.Frame(content, style='Card.TFrame')
        self.left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        camera_container = ttk.Frame(self.left_frame, style='Card.TFrame')
        camera_container.pack(pady=10)
        
        self.camera_label = ttk.Label(camera_container)
        self.camera_label.pack()
        
        # Controls and results (right side)
        self.right_frame = ttk.Frame(content, style='Card.TFrame')
        self.right_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0))
        
        # Controls section
        controls_frame = ttk.Frame(self.right_frame, style='Card.TFrame')
        controls_frame.pack(fill=tk.X, pady=(0, 20))
        
        controls_title = ttk.Label(controls_frame, text="Controls", style='Subtitle.TLabel')
        controls_title.pack(pady=(0, 10))
        
        # Modern gradient buttons
        self.camera_btn = GradientButton(
            controls_frame,
            text="⏹ Stop Camera",
            command=self.toggle_camera,
            width=250
        )
        self.camera_btn.pack(pady=5)
        
        self.save_btn = GradientButton(
            controls_frame,
            text=" 💾   Save Results",
            command=self.save_current_results,
            width=250
        )
        self.save_btn.pack(pady=5)
        
        # Results section
        results_frame = ttk.Frame(self.right_frame, style='Card.TFrame')
        results_frame.pack(fill=tk.BOTH, expand=True)
        
        results_title = ttk.Label(results_frame, text="Current Results", style='Subtitle.TLabel')
        results_title.pack(pady=(0, 10))
        
        # Score display
        self.score_var = tk.StringVar(value="Score: 0%")
        score_label = ttk.Label(
            results_frame,
            textvariable=self.score_var,
            style='Score.TLabel'
        )
        score_label.pack(pady=10)
        
        # Details text area
        self.details_text = tk.Text(
            results_frame,
            height=8,
            width=30,
            font=('Helvetica', 12),
            bg=self.colors['bg'],
            fg=self.colors['fg'],
            relief='flat',
            padx=15,
            pady=15
        )
        self.details_text.pack(pady=10, fill=tk.BOTH)
        
        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        status_frame = ttk.Frame(main_container, style='Main.TFrame')
        status_frame.pack(fill=tk.X, pady=(20, 0))
        
        status_label = ttk.Label(
            status_frame,
            textvariable=self.status_var,
            style='Subtitle.TLabel'
        )
        status_label.pack(side=tk.LEFT)
        
    def initialize_camera(self):
        """Initialize webcam capture"""
        self.webcam = cv2.VideoCapture(0)
        if not self.webcam.isOpened():
            messagebox.showerror("Error", "Could not open webcam")
            return
            
        self.camera_running = True
        self.camera_thread = threading.Thread(target=self.update_camera, daemon=True)
        self.camera_thread.start()
        self.update_gui()
        
    def update_camera(self):
        """Camera capture thread"""
        while self.camera_running:
            ret, frame = self.webcam.read()
            if ret:
                processed_frame = self.process_frame(frame)
                try:
                    self.frame_queue.put_nowait(processed_frame)
                except queue.Full:
                    try:
                        self.frame_queue.get_nowait()
                        self.frame_queue.put_nowait(processed_frame)
                    except queue.Empty:
                        pass
                        
    def update_gui(self):
        """Update GUI with camera feed"""
        if self.camera_running:
            try:
                frame = self.frame_queue.get_nowait()
                self.last_frame = frame
                
                # Convert frame to PhotoImage
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame = Image.fromarray(frame)
                frame = frame.resize((800, 600))
                photo = ImageTk.PhotoImage(image=frame)
                
                self.camera_label.configure(image=photo)
                self.camera_label.image = photo
                
            except queue.Empty:
                pass
                
            self.root.after(10, self.update_gui)
            
    def toggle_camera(self):
        """Toggle camera with visual feedback"""
        if self.camera_running:
            self.camera_running = False
            self.camera_btn.configure(text="▶ Start Camera")
            self.show_status("Camera stopped", 'warning')
            if self.webcam:
                self.webcam.release()
        else:
            self.initialize_camera()
            self.camera_btn.configure(text="⏹ Stop Camera")
            self.show_status("Camera started", 'success')
            
    def process_frame(self, frame):
        """Process a single frame"""
        # Preprocess the image
        gray, edges = self.preprocess_image(frame)
        
        # Find corners of the OMR sheet
        corners = self.find_corners(edges)
        if corners is None:
            return frame
            
        # Get warped view of the sheet
        warped, matrix = self.get_warped_image(frame, corners)
        warped_gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
        
        # Find and analyze bubbles
        marked_answers, bubble_centers = self.find_bubbles(warped_gray)
        
        # Store marked answers for potential saving
        self.last_marked_answers = marked_answers
        
        # Draw results on warped image
        result_warped = self.draw_bubble_results(warped, marked_answers, bubble_centers)
        
        # Calculate score
        score = self.grade_answers(marked_answers)
        self.last_score = score
        
        # Update score display
        self.score_var.set(f"Score: {score:.1f}%")
        
        # Update details display
        self.update_details_display(marked_answers)
        
        # Draw score
        self.draw_score(result_warped, score)
        
        # Warp the result back to original perspective
        h, w = frame.shape[:2]
        inv_matrix = cv2.getPerspectiveTransform(
            np.float32([[0, 0], [w, 0], [w, h], [0, h]]),
            self.order_points(corners)
        )
        final_result = cv2.warpPerspective(
            result_warped, inv_matrix, (frame.shape[1], frame.shape[0])
        )
        
        # Combine with original frame
        mask = np.any(final_result != 0, axis=2)
        frame[mask] = final_result[mask]
        
        return frame
        
    def update_details_display(self, marked_answers):
        """Update the details text widget with current results"""
        if marked_answers is None:
            return
            
        self.details_text.delete(1.0, tk.END)
        correct_count = sum(1 for i, ans in enumerate(marked_answers) 
                          if ans == self.answer_key[i])
        wrong_count = len(marked_answers) - correct_count
        
        details = f"""Questions: {len(marked_answers)}
Correct: {correct_count}
Wrong: {wrong_count}
Marks: {correct_count * 4}
Negative: {wrong_count * -1}
Final Score: {correct_count * 4 + wrong_count * -1}
"""
        self.details_text.insert(tk.END, details)
        
    def preprocess_image(self, frame):
        """Apply image preprocessing steps"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 1)
        edges = cv2.Canny(blur, 10, 50)
        return gray, edges
        
    def find_corners(self, edges):
        """Find corners of the OMR sheet"""
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return None
            
        page_contour = max(contours, key=cv2.contourArea)
        peri = cv2.arcLength(page_contour, True)
        corners = cv2.approxPolyDP(page_contour, 0.02 * peri, True)
        
        if len(corners) != 4:
            return None
            
        return corners.reshape(4, 2)
        
    def order_points(self, pts):
        """Order points in top-left, top-right, bottom-right, bottom-left order"""
        rect = np.zeros((4, 2), dtype=np.float32)
        
        s = pts.sum(axis=1)
        rect[0] = pts[np.argmin(s)]
        rect[2] = pts[np.argmax(s)]
        
        diff = np.diff(pts, axis=1)
        rect[1] = pts[np.argmin(diff)]
        rect[3] = pts[np.argmax(diff)]
        
        return rect
        
    def get_warped_image(self, image, corners):
        """Apply perspective transform to get top-down view"""
        ordered_corners = self.order_points(corners)
        
        width = 800
        height = 1000
        
        dst_points = np.array([
            [0, 0],
            [width, 0],
            [width, height],
            [0, height]
        ], dtype=np.float32)
        
        matrix = cv2.getPerspectiveTransform(ordered_corners, dst_points)
        warped = cv2.warpPerspective(image, matrix, (width, height))
        
        return warped, matrix
        
    def find_bubbles(self, warped_gray):
        """Find and analyze bubble answers"""
        _, thresh = cv2.threshold(warped_gray, 170, 255, cv2.THRESH_BINARY_INV)
        
        bubble_height = warped_gray.shape[0] // self.questions
        bubble_width = warped_gray.shape[1] // self.choices
        
        marked_answers = []
        bubble_centers = []
        
        for i in range(self.questions):
            row_answers = []
            row_centers = []
            y = i * bubble_height + bubble_height // 4
            
            for j in range(self.choices):
                x = j * bubble_width + bubble_width // 4
                
                roi = thresh[y:y + bubble_height//2, x:x + bubble_width//2]
                total = cv2.countNonZero(roi)
                row_answers.append(total)
                
                # Store center of each bubble
                center_x = x + bubble_width//4
                center_y = y + bubble_height//4
                row_centers.append((center_x, center_y))
            
            if max(row_answers) > 1000:
                marked_answers.append(row_answers.index(max(row_answers)))
            else:
                marked_answers.append(-1)
            
            bubble_centers.append(row_centers)
                
        return marked_answers, bubble_centers
        
    def draw_bubble_results(self, warped_image, marked_answers, bubble_centers):
        """Draw colored circles on the bubbles"""
        overlay = warped_image.copy()
        
        for q_idx, (marked, centers) in enumerate(zip(marked_answers, bubble_centers)):
            if marked == -1:
                continue
                
            correct_answer = self.answer_key[q_idx]
            
            # Draw filled circle for marked answer
            center = centers[marked]
            color = (0, 255, 0) if marked == correct_answer else (0, 0, 255)
            cv2.circle(overlay, center, 30, color, -1)
            
            # If marked answer was wrong, show correct answer in green
            if marked != correct_answer:
                correct_center = centers[correct_answer]
                cv2.circle(overlay, correct_center, 30, (0, 255, 0), -1)
        
        # Blend the overlay with the original image
        alpha = 0.4
        warped_image = cv2.addWeighted(overlay, alpha, warped_image, 1 - alpha, 0)
        
        return warped_image
        
    def draw_score(self, image, score):
        """Draw score with enhanced visibility"""
        h, w = image.shape[:2]
        
        score_str = f"Score: {score:.1f}%"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.5
        thickness = 3
        
        (text_width, text_height), baseline = cv2.getTextSize(
            score_str, font, font_scale, thickness
        )
        text_x = (w - text_width) // 2
        text_y = text_height + 30
        
        # Draw white background
        padding = 10
        cv2.rectangle(
            image,
            (text_x - padding, text_y - text_height - padding),
            (text_x + text_width + padding, text_y + padding),
            (255, 255, 255),
            -1
        )
        
        # Draw score text
        cv2.putText(
            image,
            score_str,
            (text_x, text_y),
            font,
            font_scale,
            (0, 255, 0),
            thickness
        )
        
    def grade_answers(self, marked_answers):
        """Grade the answers and calculate score"""
        if len(marked_answers) != len(self.answer_key):
            return 0
            
        correct = sum(1 for i in range(len(self.answer_key))
                     if marked_answers[i] == self.answer_key[i])
        score = (correct / len(self.answer_key)) * 100
        return score
        
    def show_status(self, message, message_type='info'):
        """Show status message with color coding"""
        color_map = {
            'info': self.colors['fg'],
            'success': self.colors['success'],
            'error': self.colors['error'],
            'warning': self.colors['warning']
        }
        self.status_var.set(message)
        self.root.after(3000, lambda: self.status_var.set("Ready"))
        
    def save_current_results(self):
        """Enhanced save function with visual feedback"""
        if self.last_marked_answers is None or self.last_frame is None:
            self.show_status("No results to save!", 'warning')
            messagebox.showwarning("Warning", "No results to save!")
            return
            
        try:
            filename = "omr_results1.xlsx"
            
            # Create directory for saving images if it doesn't exist
            os.makedirs("omr_images", exist_ok=True)
            
            # Calculate metrics
            total_questions = len(self.last_marked_answers)
            correct_answers = sum(1 for i, ans in enumerate(self.last_marked_answers)
                                if ans == self.answer_key[i])
            wrong_answers = total_questions - correct_answers
            marks_obtained = correct_answers * 4
            negative_marks = wrong_answers * -1
            final_score = marks_obtained + negative_marks
            percentage = (final_score / (total_questions * 4)) * 100
            
            # Increment s_no when saving
            self.current_s_no += 1
            
            # Generate unique image filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            image_filename = f"omr_images/omr_sheet_{self.current_s_no}_{timestamp}.png"
            
            # Save the frame image
            cv2.imwrite(image_filename, self.last_frame)
            
            # Check if Excel file exists
            if os.path.exists(filename):
                workbook = openpyxl.load_workbook(filename)
                sheet = workbook.active
            else:
                workbook = openpyxl.Workbook()
                sheet = workbook.active
                
                # Write headers
                headers = [
                    'S.No',
                    'Total Questions',
                    'Correct Answers',
                    'Wrong Answers',
                    'Marks Obtained',
                    'Negative Marks',
                    'Final Score',
                    'Percentage',
                    'Image'
                ]
                for col, header in enumerate(headers, 1):
                    cell = sheet.cell(row=1, column=col, value=header)
                    cell.font = Font(bold=True)
                    
            # Find next row to write
            next_row = sheet.max_row + 1
            
            # Write results
            results = [
                self.current_s_no,
                total_questions,
                correct_answers,
                wrong_answers,
                marks_obtained,
                negative_marks,
                final_score,
                f"{percentage:.2f}"
            ]
            
            for col, value in enumerate(results, 1):
                cell = sheet.cell(row=next_row, column=col, value=value)
                
            # Add image directly to the cell
            img = XLImage(image_filename)
            img.width = 200  # Set width to 200 pixels
            img.height = 150  # Set height to 150 pixels
            
            # Add image to the last column
            image_column = len(results) + 1
            cell_reference = f"{get_column_letter(image_column)}{next_row}"
            sheet.add_image(img, cell_reference)
            
            # Adjust row height to accommodate image
            sheet.row_dimensions[next_row].height = 120
            
            # Adjust column widths
            for col in sheet.columns:
                max_length = 0
                column = col[0].column_letter
                for cell in col:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(cell.value)
                    except:
                        pass
                adjusted_width = (max_length + 2)
                sheet.column_dimensions[column].width = max(adjusted_width, 15)
                
            # Make the image column wider
            sheet.column_dimensions[get_column_letter(image_column)].width = 30
            
            # Save the workbook
            workbook.save(filename)
            
            self.show_status("Results saved successfully!", 'success')
            messagebox.showinfo("Success", "Results saved successfully!")
            
        except Exception as e:
            self.show_status(f"Error saving results: {str(e)}", 'error')
            messagebox.showerror("Error", f"Error saving results: {str(e)}")
            
    def on_closing(self):
        """Clean up resources before closing"""
        self.camera_running = False
        if self.webcam:
            self.webcam.release()
        self.root.destroy()
        
if __name__ == "__main__":
    root = tk.Tk()
    app = OMRScannerGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop() 