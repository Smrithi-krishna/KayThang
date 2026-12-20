ALTER TABLE public.publications
    ADD COLUMN IF NOT EXISTS previewed_by uuid REFERENCES auth.users(id),
    ADD COLUMN IF NOT EXISTS previewed_at timestamptz;

ALTER TABLE public.publications
    DROP CONSTRAINT IF EXISTS publications_preview_confirmation_consistency;

ALTER TABLE public.publications
    ADD CONSTRAINT publications_preview_confirmation_consistency CHECK (
        (previewed_by IS NULL AND previewed_at IS NULL)
        OR
        (previewed_by IS NOT NULL AND previewed_at IS NOT NULL)
    );

CREATE OR REPLACE FUNCTION public.record_publication_preview(
    p_publication_id uuid,
    p_staff_id uuid
)
RETURNS public.publications
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    selected_publication public.publications;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Staff access required' USING ERRCODE = '42501';
    END IF;

    UPDATE public.publications
    SET previewed_by = p_staff_id,
        previewed_at = now()
    WHERE id = p_publication_id
    RETURNING * INTO selected_publication;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication not found' USING ERRCODE = 'P0002';
    END IF;

    RETURN selected_publication;
END;
$$;

CREATE OR REPLACE FUNCTION public.review_publication(
    p_publication_id uuid,
    p_staff_id uuid
)
RETURNS public.publications
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    selected_publication public.publications;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Staff access required' USING ERRCODE = '42501';
    END IF;

    SELECT * INTO selected_publication
    FROM public.publications
    WHERE id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication not found' USING ERRCODE = 'P0002';
    END IF;
    IF selected_publication.status <> 'pending_review' THEN
        RAISE EXCEPTION 'Publication is no longer awaiting review' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.previewed_by IS DISTINCT FROM p_staff_id
       OR selected_publication.previewed_at IS NULL THEN
        RAISE EXCEPTION 'A successful preview is required before review' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.reviewed_by IS NOT NULL
       AND selected_publication.reviewed_by IS DISTINCT FROM p_staff_id THEN
        RAISE EXCEPTION 'Publication was reviewed by another staff member' USING ERRCODE = '23514';
    END IF;

    IF selected_publication.reviewed_by IS NULL THEN
        UPDATE public.publications
        SET reviewed_by = p_staff_id, reviewed_at = now()
        WHERE id = p_publication_id
        RETURNING * INTO selected_publication;
    END IF;
    RETURN selected_publication;
END;
$$;

CREATE OR REPLACE FUNCTION public.publish_publication(
    p_publication_id uuid,
    p_staff_id uuid
)
RETURNS public.publications
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    selected_publication public.publications;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Staff access required' USING ERRCODE = '42501';
    END IF;
    PERFORM pg_advisory_xact_lock(hashtext('kaithangu-publication-publish'), 1);
    SELECT * INTO selected_publication FROM public.publications
    WHERE id = p_publication_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication not found' USING ERRCODE = 'P0002';
    END IF;
    IF selected_publication.status = 'published' THEN RETURN selected_publication; END IF;
    IF selected_publication.status <> 'pending_review' THEN
        RAISE EXCEPTION 'Publication is no longer awaiting review' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.previewed_by IS DISTINCT FROM p_staff_id
       OR selected_publication.previewed_at IS NULL
       OR selected_publication.reviewed_by IS DISTINCT FROM p_staff_id
       OR selected_publication.reviewed_at IS NULL THEN
        RAISE EXCEPTION 'Publication review is required' USING ERRCODE = '23514';
    END IF;
    UPDATE public.publications SET status = 'superseded' WHERE status = 'published';
    UPDATE public.publications
    SET status = 'published', published_by = p_staff_id, published_at = now()
    WHERE id = p_publication_id RETURNING * INTO selected_publication;
    RETURN selected_publication;
END;
$$;

REVOKE ALL ON FUNCTION public.record_publication_preview(uuid, uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.record_publication_preview(uuid, uuid) TO service_role;
