from django.contrib import admin
from .models import Submission, SubmissionAuthor, ReviewAssignment, Review

admin.site.register(Submission)
admin.site.register(SubmissionAuthor)
admin.site.register(ReviewAssignment)
admin.site.register(Review)