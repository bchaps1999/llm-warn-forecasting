"""Build source-only rich WARN evidence without reference or derived industries.

Python extends the existing LLM packets. Inputs: frozen warn-live row and optional
version-aligned raw source fields. Outputs: rich model facts and field provenance.
No files, network, API keys or paid calls. Explicit codes and derived enrichments
are excluded; original agency activity text can remain as observed evidence.
"""

import json
import math
import re

RICH_SCHEMA = 'warn-establishment-rich-v1'
FIELDS = (
    'employer_name_verbatim', 'state', 'location', 'site_address',
    'affected_site_address', 'affected_site_city', 'site_role', 'site_address_basis',
    'letter_date', 'agency_received_date', 'agency_notification_date',
    'agency_processed_date', 'notification_reference_date',
    'notification_reference_date_basis', 'notice_date', 'notice_date_precision',
    'notice_date_basis', 'effective_date', 'effective_date_precision',
    'effective_date_basis', 'effective_date_end', 'effective_date_end_precision',
    'effective_date_end_basis', 'worker_count_scope', 'worker_count_scope_basis',
    'layoff_type', 'is_temporary', 'is_amendment', 'is_amended', 'current_version',
    'source_status', 'timing_qc',
)
# Exact semantic source-column allowlist, normalized for punctuation/case only.
RAW_KEYS = frozenset((
    'company', 'companyname', 'employer', 'employername', 'businessname',
    'streetaddress', 'address', 'city', 'county', 'state', 'zip', 'zipcode',
    'location', 'industry', 'industrydescription', 'industryname', 'industrysector',
    'industrytype', 'industrycategory', 'businesstype',
    'businessdescription', 'businessactivity', 'descriptionofbusiness',
    'noticetype', 'layofftype', 'reason', 'reasonforlayoff', 'notes', 'comments',
    'description', 'occupation', 'occupations', 'jobtitles', 'positionsaffected',
    'union', 'unionname', 'temporarypermanent', 'closurelayoff',
    'numberofemployeesaffected', 'employeesaffected', 'numberofworkers',
    'noticedate', 'layoffdate', 'effectivedate', 'receiveddate',
))
IA_HEADERS = ('Company', 'Street Address', 'City', 'County', 'State', 'ZIP',
              'Notice Type', 'Number of Employees Affected', 'Notice Date',
              'Layoff Date', 'Local Workforce Area', 'Industry')


def key_name(value):
    return re.sub(r'[^a-z0-9]', '', value.casefold())


def safe_raw_field(key, value):
    """Accept original semantic text, never explicit NAICS/SIC codes or tags."""
    if not isinstance(key, str) or key_name(key) not in RAW_KEYS:
        return False
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return False
    text = str(value).strip()
    if not text or re.search(r'\b(?:NAICS|SIC)\b', text, re.I):
        return False
    if key_name(key).startswith('industry') and re.match(r'^\d{2,6}(?:\D|$)', text):
        return False
    return not isinstance(value, float) or math.isfinite(value)


def typed_source_fields(value, state, details=None):
    """Decode only keyed raw source fields or the documented Iowa typed layout."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            return {}
    if isinstance(value, dict):
        return value
    if (state == 'IA' and isinstance(value, list) and len(value) == len(IA_HEADERS)
            and all(isinstance(c, dict) and set(c) == {'type', 'value'} for c in value)):
        return {k: v['value'] for k, v in zip(IA_HEADERS, value)}
    if (state == 'IA' and isinstance(value, list) and len(value) == len(IA_HEADERS)
            and all(v is None or isinstance(v, (str, int, float)) for v in value)):
        return dict(zip(IA_HEADERS, value))
    if state == 'IA' and isinstance(value, list) and len(value) == 10:
        details = details if isinstance(details, dict) else {}
        artifact = details.get('source_artifact', '')
        allowed = {
            'agency/ia_archive/WARN_20200420-2-20210309153239.xlsx': 'typed',
            'agency/ia_archive/WARN_20180503-20210309152211.xlsx': 'typed',
            'agency/ia_archive/warn_20150812-20161227190458.pdf': 'plain',
        }
        if artifact not in allowed or not str(details.get('source_row', '')).startswith(artifact + ':'):
            return {}
        if allowed[artifact] == 'typed':
            if not all(isinstance(c, dict) and set(c) == {'type', 'value'} for c in value):
                return {}
            value = [c['value'] for c in value]
        elif not all(v is None or isinstance(v, (str, int, float)) for v in value):
            return {}
        headers = ('Company', 'Address', 'City', 'County', 'State', 'ZIP',
                   'Notice Type', 'Employees Affected', 'Notice Date', 'Layoff Date')
        return dict(zip(headers, value))
    if (state == 'LA' and isinstance(value, list) and len(value) in {5, 6}
            and all(v is None or isinstance(v, (str, int, float)) for v in value)):
        # Documented LA archive/current source layouts; no guessed generic array.
        headers = ['Company Name'] + (['Address'] if len(value) == 6 else []) + [
            'Notice Date', 'Layoff Date', 'Employees Affected', 'Industry']
        return dict(zip(headers, value))
    return {}


def rich_facts(row, raw_extra=None):
    """Use available facts with roles intact, never infer missing site/date fields."""
    employer = str(row.get('employer_name') or row.get('employer') or '').strip()
    if not employer:
        raise ValueError('Employer required')
    facts, provenance = {'employer': employer}, {'employer': 'warn-live.employer_name'}
    for field in FIELDS:
        value = row.get(field)
        if value is not None and str(value).strip():
            facts[field] = str(value).strip()
            provenance[field] = 'warn-live.' + field
    workers = row.get('employees_affected', row.get('workers'))
    if workers is not None and str(workers).strip():
        number = float(workers)
        if not math.isfinite(number) or number < 0:
            raise ValueError('Invalid workers')
        facts['workers'] = number
        provenance['workers'] = 'warn-live.employees_affected'
    try:
        details = json.loads(row.get('source_details') or '{}')
    except (ValueError, TypeError):
        details = {}
    containers, unsupported = [], []
    if raw_extra is not None:
        parsed = typed_source_fields(raw_extra, row.get('state'), details)
        containers.append(('notice_versions.raw_extra', parsed))
        if not parsed and raw_extra:
            unsupported.append('notice_versions.raw_extra')
    if isinstance(details, dict):
        for container in ('raw_fields', 'raw_cells'):
            value = typed_source_fields(details.get(container), row.get('state'), details)
            if value:
                containers.append(('source_details.' + container, value))
            elif details.get(container):
                unsupported.append('source_details.' + container)
    source_fields, sources, exclusions = {}, {}, []
    for container, values in containers:
        for key, value in values.items():
            ident = container + ':' + str(key)
            if safe_raw_field(key, value):
                source_fields[ident] = str(value).strip()
                sources[ident] = container
            else:
                exclusions.append(ident)
    if source_fields:
        facts['source_fields'] = source_fields
        provenance['source_fields'] = sources
    validate_facts(facts)
    return facts, dict(fields=provenance, excluded_source_fields=sorted(exclusions),
                       unsupported_source_containers=unsupported,
                       derived_industry_policy='never use export industry/NAICS/SIC or identity enrichments')


def validate_facts(facts):
    """Reject arbitrary rich packet fields and non-source industry/code inputs."""
    if (not isinstance(facts, dict) or set(facts) - {*FIELDS, 'employer', 'workers', 'source_fields'}
            or not isinstance(facts.get('employer'), str) or not facts['employer'].strip()):
        raise ValueError('Invalid rich evidence fields')
    for key, value in facts.items():
        if key == 'workers':
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError('Invalid rich workers')
        elif key == 'source_fields':
            if not isinstance(value, dict):
                raise ValueError('Source fields must be keyed')
            for ident, text in value.items():
                if not isinstance(ident, str) or ':' not in ident:
                    raise ValueError('Source field provenance required')
                container, name = ident.split(':', 1)
                if container not in {'notice_versions.raw_extra', 'source_details.raw_fields', 'source_details.raw_cells'} or not isinstance(text, str) or not safe_raw_field(name, text):
                    raise ValueError('Unsafe source field')
        elif not isinstance(value, str) or not value.strip():
            raise ValueError('Rich facts must be nonempty observed strings')
