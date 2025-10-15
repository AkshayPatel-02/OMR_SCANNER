import cv2
import numpy as np
import os
from datetime import datetime
import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, Alignment
from openpyxl.drawing.image import Image
from PIL import Image as PILImage
import io
class OMRScanner:
    def __init__(self):
        self.answer_key = [0, 2, 0, 3, 3]  # A, C, A, D, D
        self.questions = 5
        self.choices = 5
        self.webcam = None
        self.last_marked_answers = None
        self.last_score = 0
        self.last_frame = None
        self.current_s_no = 0
        
    def initialize_camera(self):
        """Initialize webcam capture"""
        self.webcam = cv2.VideoCapture(0)
        if not self.webcam.isOpened():
            raise Exception("Could not open webcam")
            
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
        
        (text_width, text_height), baseline = cv2.getTextSize(score_str, font, font_scale, thickness)
        text_x = (w - text_width) // 2
        text_y = text_height + 30
        
        # Draw white background
        padding = 10
        cv2.rectangle(image, 
                     (text_x - padding, text_y - text_height - padding),
                     (text_x + text_width + padding, text_y + padding),
                     (255, 255, 255),
                     -1)
        
        # Draw score text
        cv2.putText(image, score_str,
                   (text_x, text_y),
                   font,
                   font_scale,
                   (0, 255, 0),
                   thickness)
        
    def grade_answers(self, marked_answers):
        """Grade the answers and calculate score"""
        if len(marked_answers) != len(self.answer_key):
            return 0
            
        correct = sum(1 for i in range(len(self.answer_key)) 
                     if marked_answers[i] == self.answer_key[i])
        score = (correct / len(self.answer_key)) * 100
        return score
        
    def compress_image(self, image_path, max_size=(800, 600)):
        """Compress image while maintaining aspect ratio"""
        with PILImage.open(image_path) as img:
            img.thumbnail(max_size, PILImage.LANCZOS)
            
            # Save to a bytes buffer
            buffer = io.BytesIO()
            img.save(buffer, format="PNG")
            buffer.seek(0)
            return buffer
    
    def save_results(self, marked_answers, score, frame):
        """Save OMR results and image in Excel"""
        try:
            filename = "omr_results.xlsx"
            
            # Create directory for saving images if it doesn't exist
            os.makedirs("omr_images", exist_ok=True)
            
            # Calculate metrics
            total_questions = len(marked_answers)
            correct_answers = sum(1 for i, ans in enumerate(marked_answers) if ans == self.answer_key[i])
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
            cv2.imwrite(image_filename, frame)
            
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
            img = Image(image_filename)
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
            
            print(f"Results and image saved to {filename}")
            return True
            
        except Exception as e:
            print(f"Error saving results: {e}")
            return False
        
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
        
        # Draw score
        self.draw_score(result_warped, score)
        
        # Warp the result back to original perspective
        h, w = frame.shape[:2]
        inv_matrix = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), 
                                               self.order_points(corners))
        final_result = cv2.warpPerspective(result_warped, inv_matrix, (frame.shape[1], frame.shape[0]))
        
        # Combine with original frame
        mask = np.any(final_result != 0, axis=2)
        frame[mask] = final_result[mask]
        
        return frame
        
    def run(self):
        """Main loop for real-time OMR scanning"""
        self.initialize_camera()
        
        while True:
            ret, frame = self.webcam.read()
            if not ret:
                break
                
            processed_frame = self.process_frame(frame)
            cv2.imshow('OMR Scanner', processed_frame)
            
            # Store the last frame for potential saving
            self.last_frame = processed_frame
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('s'):
                # Save results when 's' is pressed
                if self.last_marked_answers and self.last_frame is not None:
                    saved = self.save_results(self.last_marked_answers, self.last_score, self.last_frame)
                    if saved:
                        cv2.putText(processed_frame, "Results Saved!", (50, 100), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                    else:
                        cv2.putText(processed_frame, "Save Failed!", (50, 100), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                
        self.webcam.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    scanner = OMRScanner()
    scanner.run()