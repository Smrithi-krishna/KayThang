CREATE OR REPLACE FUNCTION public.stage_publication(
    p_publication_id uuid,
    p_title text,
    p_office_name text,
    p_original_filename text,
    p_storage_path text,
    p_file_size bigint,
    p_sha256 text,
    p_staff_id uuid
)
RETURNS public.publications
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    staged_publication public.publications;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Publication staging requires authorised staff' USING ERRCODE = '42501';
    END IF;
    IF p_title IS NULL OR char_length(p_title) NOT BETWEEN 1 AND 160 THEN
        RAISE EXCEPTION 'Publication title is invalid' USING ERRCODE = '22023';
    END IF;
    IF p_original_filename IS NULL OR char_length(p_original_filename) NOT BETWEEN 1 AND 255 THEN
        RAISE EXCEPTION 'Publication filename is invalid' USING ERRCODE = '22023';
    END IF;
    IF p_file_size IS NULL OR p_file_size <= 0 THEN
        RAISE EXCEPTION 'Publication file size is invalid' USING ERRCODE = '22023';
    END IF;
    IF p_sha256 IS NULL OR p_sha256 !~ '^[0-9a-f]{64}$' THEN
        RAISE EXCEPTION 'Publication hash is invalid' USING ERRCODE = '22023';
    END IF;

    INSERT INTO public.publications (
        id, title, office_name, original_filename, storage_path,
        file_size, sha256, status, uploaded_by
    )
    VALUES (
        p_publication_id, p_title, p_office_name, p_original_filename,
        p_storage_path, p_file_size, p_sha256, 'pending_review', p_staff_id
    )
    RETURNING * INTO staged_publication;

    RETURN staged_publication;
END;
$$;

REVOKE ALL ON TABLE public.publications FROM service_role;
GRANT SELECT ON TABLE public.publications TO service_role;

REVOKE ALL ON FUNCTION public.stage_publication(uuid, text, text, text, text, bigint, text, uuid)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.stage_publication(uuid, text, text, text, text, bigint, text, uuid)
    TO service_role;
