from django.db import migrations

def update_category_details(apps, schema_generator):
    CategoryName = apps.get_model('community', 'CategoryName')
    CategoryName.objects.filter(category_name='Document Version and Execution Dates').update(non_compliance_text='This category has no matching data in the uploaded documents. To comply with state requirements, associations should include the effective date of each document and any recorded amendments. Upload your most recent governing documents with cover pages or execution sections clearly marked to begin compliance review.')
    CategoryName.objects.filter(category_name='Statutory References and Alignment').update(non_compliance_text='No references to applicable state statutes were found. To ensure compliance, governing documents should align with current state laws (e.g., Florida Statutes § 718, § 719, or § 720). Upload documents that include provisions related to board powers, member rights, and statutory obligations for analysis.')
    CategoryName.objects.filter(category_name='Reserve Fund Disclosures and Funding Requirements').update(non_compliance_text='This category has no matching data. Reserve funding disclosures are essential for financial planning and statutory compliance. Upload your annual budget, reserve schedule, or any document outlining reserve funding practices to initiate review.')
    CategoryName.objects.filter(category_name='Election Procedures and Board Composition').update(non_compliance_text='No references were found regarding elections or board structure. To meet legal standards, documents should outline director eligibility, election timelines, and term limits. Upload your bylaws or election policy to begin analysis.')
    CategoryName.objects.filter(category_name='Budget and Financial Transparency').update(non_compliance_text='This category lacks financial transparency data. State law often requires budget adoption procedures, member notice, and audit/reporting practices. Upload recent financial policies, budget reports, or bylaws containing financial sections.')
    CategoryName.objects.filter(category_name='Architectural Control Guidelines').update(non_compliance_text='No architectural guidelines were found in the uploaded documents. To comply, associations must define procedures for reviewing and approving exterior changes. Upload your architectural guidelines, design standards, or enforcement policies to assess compliance.')
    CategoryName.objects.filter(category_name='Leasing and Transfer Restrictions').update(non_compliance_text='Leasing or ownership transfer provisions are not present in the documents reviewed. Upload any leasing policy, declaration section, or addendum that outlines rental restrictions, approval processes, or duration limits to complete this category.')
    CategoryName.objects.filter(category_name='Enforcement and Fine Procedures').update(non_compliance_text='This category has no matching data. Governing documents should specify rules enforcement procedures, notice requirements, and fine schedules. Upload your enforcement policy, rules and regulations, or relevant sections of the declaration or bylaws.')
    CategoryName.objects.filter(category_name='Insurance Requirements and Risk Mitigation').update(non_compliance_text='No insurance provisions were found. State law often requires specific coverage levels for property, liability, and fidelity. Upload insurance policies, governing document provisions, or board resolutions that address coverage requirements.')
    CategoryName.objects.filter(category_name='Safety Disclosures and Engineering Reports').update(non_compliance_text='No references to safety inspections, structural reports, or disclosure requirements were found. Upload milestone inspections, reserve studies, or maintenance reports to evaluate this critical compliance category.')
    CategoryName.objects.filter(category_name='Member Access to Records').update(non_compliance_text='This category has no matching information. Associations are typically required to maintain and provide access to official records within statutory timeframes. Upload your record retention policy, bylaws, or board rules to begin review.')
    CategoryName.objects.filter(category_name='Anti-Discrimination and Accessibility').update(non_compliance_text='No data was found addressing anti-discrimination or accessibility compliance. Documents should include statements or provisions aligned with Fair Housing Act or ADA requirements. Upload policies or governing language that reflect your commitment to compliance.')
    CategoryName.objects.filter(category_name='Board Member Certification & Education Requirements').update(non_compliance_text='This category lacks reference to board member training or certification. Florida law mandates training or written certification for all new directors. Upload board training acknowledgments, certification forms, or orientation materials to meet this requirement.')
    CategoryName.objects.filter(category_name='Milestone Inspections & Structural Integrity Reserve Studies (SIRS)').update(non_compliance_text='No documentation found for milestone inspections or SIRS. Florida condominium and co-op associations must comply with these mandates under SB 4D. Upload engineering reports, inspection results, or SIRS documentation to proceed with compliance review.')
    

class Migration(migrations.Migration):
    
    dependencies = [
        ('community', '0077_add_non_compliance'),
    ]

    operations = [
        migrations.RunPython(update_category_details)
    ]