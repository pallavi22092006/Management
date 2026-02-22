from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.core.mail import send_mail
from datetime import datetime, timedelta
from .models import Visitor, VisitorSchedule
from django.conf import settings
from django.contrib import messages
import json
import os
from django.views.decorators.csrf import csrf_exempt
import mimetypes

# Registration form - at root URL
def visitor_registration(request):
    success = False

    if request.method == 'POST':
        # Get form data
        visitor_name = request.POST.get('visitor_name')
        visitor_email = request.POST.get('visitor_email')
        appointment_date = request.POST.get('appointment_date')
        appointment_time = request.POST.get('appointment_time')
        document = request.FILES.get('document')
        designated_attendee = request.POST.get('designated_attendee')
        category = request.POST.get('category')
        reason = request.POST.get('reason')

        # Ensure unique visitor ID
        last_visitor = Visitor.objects.order_by('-visitor_id').first()
        next_visitor_id = last_visitor.visitor_id + 1 if last_visitor else 101

        try:
            # Validate appointment date
            appointment_date_obj = datetime.strptime(appointment_date, '%Y-%m-%d').date()
            today = datetime.today().date()
            max_date = today + timedelta(days=10)

            if appointment_date_obj < today or appointment_date_obj > max_date:
                messages.error(request, 'Appointment date must be between today and the next 10 days.')
                return redirect('home')

            # Validate appointment time
            appointment_time_obj = datetime.strptime(appointment_time, '%H:%M').time()
            if appointment_time_obj < datetime.strptime('09:00', '%H:%M').time() or appointment_time_obj > datetime.strptime('18:00', '%H:%M').time():
                messages.error(request, 'Appointment time must be between 09:00 AM and 06:00 PM.')
                return redirect('home')

            # Ensure unique visitor ID
            while Visitor.objects.filter(visitor_id=next_visitor_id).exists():
                next_visitor_id += 1

            # Save visitor data to the database
            new_visitor = Visitor(
                visitor_id=next_visitor_id,
                visitor_name=visitor_name,
                visitor_email=visitor_email,
                appointment_date=appointment_date,
                appointment_time=appointment_time,
                document=document,
                category=category,
                reason=reason,
                designated_attendee=designated_attendee,
            )
            new_visitor.save()

            # Create a corresponding VisitorSchedule object
            VisitorSchedule.objects.create(visitor=new_visitor, designated_attendee=designated_attendee)

            success = True
            messages.success(request, 'Visitor registration successful!')

        except Exception as e:
            messages.error(request, f'An error occurred: {str(e)}')
            return redirect('home')

    return render(request, 'home.html', {'success': success})

# Login view - at /login
def login_view(request):
    # If user is already logged in, redirect to dashboard
    if request.session.get('is_authenticated'):
        return redirect('dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        # Hardcoded credentials check
        if username == "Pallavi S" and password == "pallu2209":
            # Set session variables
            request.session['is_authenticated'] = True
            request.session['username'] = username
            request.session['login_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Add success message
            messages.success(request, f'Welcome back, {username}!')
            
            # Redirect to dashboard
            return redirect('dashboard')
        else:
            # Add error message
            messages.error(request, 'Invalid username or password')
            return render(request, 'login.html')
    
    return render(request, 'login.html')

# Dashboard view - at /dashboard
def dashboard_view(request):
    # Check if user is authenticated
    if not request.session.get('is_authenticated'):
        messages.warning(request, 'Please login to access the dashboard')
        return redirect('login')
    
    schedules = VisitorSchedule.objects.select_related('visitor').all()
    
    # Format the schedule data for JavaScript
    schedules_data = []
    for schedule in schedules:
        visitor = schedule.visitor
        
        # Format date like "Feb. 3, 2026"
        try:
            if isinstance(visitor.appointment_date, str):
                appointment_date = datetime.strptime(visitor.appointment_date, '%Y-%m-%d')
            else:
                appointment_date = visitor.appointment_date
            formatted_date = appointment_date.strftime('%b. %d, %Y')
        except Exception as e:
            print(f"Date formatting error: {e}")
            formatted_date = str(visitor.appointment_date)
        
        # Format time like "10:30 a.m."
        try:
            if isinstance(visitor.appointment_time, str):
                appointment_time = datetime.strptime(visitor.appointment_time, '%H:%M:%S')
            else:
                appointment_time = visitor.appointment_time
                
            hour = appointment_time.hour
            minute = appointment_time.minute
            
            if hour == 0 and minute == 0:
                formatted_time = "midnight"
            elif hour == 12 and minute == 0:
                formatted_time = "noon"
            elif hour == 12:
                if minute == 0:
                    formatted_time = "noon"
                else:
                    formatted_time = f"12:{minute:02d} p.m."
            elif hour > 12:
                formatted_time = f"{hour-12}:{minute:02d} p.m."
            elif hour == 0:
                if minute == 0:
                    formatted_time = "midnight"
                else:
                    formatted_time = f"12:{minute:02d} a.m."
            else:
                formatted_time = f"{hour}:{minute:02d} a.m."
        except Exception as e:
            print(f"Time formatting error: {e}")
            formatted_time = str(visitor.appointment_time)
        
        # Get document URL if exists
        document_url = "N/A"
        if visitor.document:
            try:
                document_url = f"/view-document/{visitor.visitor_id}/"
            except Exception as e:
                print(f"Document URL error: {e}")
                document_url = "N/A"
        
        schedule_dict = {
            'id': visitor.visitor_id,
            'name': visitor.visitor_name,
            'email': visitor.visitor_email,
            'date': formatted_date,
            'time': formatted_time,
            'attendee': schedule.designated_attendee,
            'category': visitor.category,
            'reason': visitor.reason,
            'document': document_url
        }
        schedules_data.append(schedule_dict)
    
    # Convert to JSON for template
    schedules_json = json.dumps(schedules_data)
    
    # Pass username to template
    username = request.session.get('username', 'Pallavi S')
    
    return render(request, 'dashboard.html', {
        'schedules': schedules,
        'schedules_json': schedules_json,
        'username': username,
    })

def view_document(request, visitor_id):
    try:
        visitor = get_object_or_404(Visitor, visitor_id=visitor_id)
        
        if not visitor.document:
            return HttpResponse("No document found for this visitor", status=404)
        
        document_path = visitor.document.path
        
        if not os.path.exists(document_path):
            return HttpResponse("Document file not found on server", status=404)
        
        filename = os.path.basename(document_path)
        
        with open(document_path, 'rb') as file:
            mime_type, _ = mimetypes.guess_type(document_path)
            if not mime_type:
                mime_type = 'application/octet-stream'
            
            response = HttpResponse(file.read(), content_type=mime_type)
            response['Content-Disposition'] = f'inline; filename="{filename}"'
            return response
            
    except Exception as e:
        print(f"Error serving document: {e}")
        return HttpResponse(f"Error serving document: {str(e)}", status=500)

@csrf_exempt
def api_scheduled_meets(request):
    if request.method == 'GET':
        schedules = VisitorSchedule.objects.select_related('visitor').all()
        
        schedules_data = []
        for schedule in schedules:
            visitor = schedule.visitor
            
            try:
                if isinstance(visitor.appointment_date, str):
                    appointment_date = datetime.strptime(visitor.appointment_date, '%Y-%m-%d')
                else:
                    appointment_date = visitor.appointment_date
                formatted_date = appointment_date.strftime('%b. %d, %Y')
            except Exception as e:
                formatted_date = str(visitor.appointment_date)
            
            try:
                if isinstance(visitor.appointment_time, str):
                    appointment_time = datetime.strptime(visitor.appointment_time, '%H:%M:%S')
                else:
                    appointment_time = visitor.appointment_time
                    
                hour = appointment_time.hour
                minute = appointment_time.minute
                
                if hour == 0 and minute == 0:
                    formatted_time = "midnight"
                elif hour == 12 and minute == 0:
                    formatted_time = "noon"
                elif hour == 12:
                    formatted_time = f"12:{minute:02d} p.m."
                elif hour > 12:
                    formatted_time = f"{hour-12}:{minute:02d} p.m."
                elif hour == 0:
                    formatted_time = f"12:{minute:02d} a.m."
                else:
                    formatted_time = f"{hour}:{minute:02d} a.m."
            except Exception as e:
                formatted_time = str(visitor.appointment_time)
            
            document_url = "N/A"
            if visitor.document:
                try:
                    document_url = f"/view-document/{visitor.visitor_id}/"
                except Exception as e:
                    document_url = "N/A"
            
            schedule_dict = {
                'id': visitor.visitor_id,
                'name': visitor.visitor_name,
                'email': visitor.visitor_email,
                'date': formatted_date,
                'time': formatted_time,
                'attendee': schedule.designated_attendee,
                'category': visitor.category,
                'reason': visitor.reason,
                'document': document_url
            }
            schedules_data.append(schedule_dict)
        
        return JsonResponse(schedules_data, safe=False)
    else:
        return JsonResponse({'error': 'Method not allowed'}, status=405)

# Logout view
def logout_view(request):
    # Clear session
    request.session.flush()
    messages.success(request, 'You have been successfully logged out.')
    return redirect('login')