from django.db import migrations

def update_category_details(apps, schema_generator):
    CategoryName = apps.get_model('community', 'CategoryName')
    CategoryName.objects.filter(category_name='Document Version and Execution Dates').update(compliance_requirement='All governing documents include valid execution dates and reflect the most current versions required by statute.')
    CategoryName.objects.filter(category_name='Statutory References and Alignment').update(compliance_requirement='Documents reflect all mandatory statutory provisions for the association type (HOA, Condo, Coop); deviations are flagged or referenced with legal basis.')
    CategoryName.objects.filter(category_name='Reserve Fund Disclosures and Funding Requirements').update(compliance_requirement='Budget includes properly disclosed reserve schedules; for condos/co-ops, includes SIRS if applicable or waiver with required vote documentation.')
    CategoryName.objects.filter(category_name='Election Procedures and Board Composition').update(compliance_requirement='Election procedures comply with notice periods, eligibility, voting method, and board composition as required by statutes.')
    CategoryName.objects.filter(category_name='Budget and Financial Transparency').update(compliance_requirement='Annual budget is properly adopted, includes reserve funding (if applicable), and is made available to members within statutory deadlines.')
    CategoryName.objects.filter(category_name='Architectural Control Guidelines').update(compliance_requirement='Architectural guidelines are documented, include committee structure, application timelines, and procedures aligned with statutory authority.')
    CategoryName.objects.filter(category_name='Leasing and Transfer Restrictions').update(compliance_requirement='Leasing restrictions are clearly stated in the declaration or bylaws and follow legal requirements (e.g., notice periods, caps, transfer processes).')
    CategoryName.objects.filter(category_name='Enforcement and Fine Procedures').update(compliance_requirement='Violation and fine procedures follow due process: written notice, opportunity for hearing, and documentation of enforcement authority.')
    CategoryName.objects.filter(category_name='Insurance Requirements and Risk Mitigation').update(compliance_requirement='Proof of required insurance (e.g., hazard, liability, D&O) is available, and coverage meets statutory minimums.')
    CategoryName.objects.filter(category_name='Safety Disclosures and Engineering Reports').update(compliance_requirement='Engineering reports or safety disclosures (if applicable) are completed and available for member review; non-required communities marked N/A.')
    CategoryName.objects.filter(category_name='Member Access to Records').update(compliance_requirement='Written procedure for member access to official records is in place and adheres to response timelines defined in statutes.')
    CategoryName.objects.filter(category_name='Anti-Discrimination and Accessibility').update(compliance_requirement='Non-discrimination statement or policy exists; reasonable accommodation process is available as required by Fair Housing and ADA laws.')
    CategoryName.objects.filter(category_name='Board Member Certification & Education Requirements').update(compliance_requirement='All current board members have valid state-required certification or affidavit on file within the deadline post-election or appointment.')
    CategoryName.objects.filter(category_name='Milestone Inspections & Structural Integrity Reserve Studies (SIRS)').update(compliance_requirement='For 3+ story condos/co-ops: valid Milestone Inspection report and Structural Integrity Reserve Study (SIRS) uploaded and compliant with law.')
    

class Migration(migrations.Migration):
    
    dependencies = [
        ('community', '0071_boardmember_residence_status_and_more'),
    ]

    operations = [
        migrations.RunPython(update_category_details)
    ]