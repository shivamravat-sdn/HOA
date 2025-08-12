from django.db import migrations

def create_board_requirements(apps, schema_generator):
    BoardRequirements = apps.get_model('community', 'BoardRequirements')
    requirements = '<h3><strong>Florida Board Member Certification &amp; Continuing Education Requirements</strong></h3><p><strong>(HOAs &amp; Condominiums)</strong></p><p><strong>Effective July 1, 2024</strong>, all board members serving on Florida homeowners associations (HOAs) and condominium associations are required to complete a 4-hour DBPR-approved board certification course within 90 days of being elected or appointed. This course replaces the prior option to self-certify by affirming review of governing documents.</p><h3><strong>For existing board members:</strong></h3><ul><li>HOA board members elected before July 1, 2024, must complete the 4-hour course no later than June 30, 2028, provided they continue uninterrupted service.</li><li>Condo board members elected before July 1, 2024, must complete the course by June 30, 2025.</li></ul><h3><strong>Annual continuing education is also required:</strong></h3><ul><li>HOA board members must complete 4 or 8 hours of CE per year, depending on the size of the association</li><li><em>(4 hours for associations with fewer than 2,500 parcels; 8 hours for 2,500 or more).</em></li><li>Condo board members must complete 1 hour of CE annually, focused specifically on recent changes to condominium law.</li></ul><p><strong style="color: rgb(161, 0, 0);">Failure to comply with certification or CE requirements results in automatic suspension from the board. Associations must retain certification and CE records for at least five years.</strong></p>'
    BoardRequirements.objects.create(type='requirements', requirements=requirements)
    BoardRequirements.objects.create(type='classes_url', certification_classes='https://educationpathways.biz/product/florida-board-members/')
    
class Migration(migrations.Migration):
    
    dependencies = [
        ('community', '0075_boardmember_community'),
    ]

    operations = [
        migrations.RunPython(create_board_requirements)
    ]