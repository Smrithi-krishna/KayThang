CREATE TABLE IF NOT EXISTS public.publications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    title text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 160),
    office_name text NOT NULL,
    original_filename text NOT NULL CHECK (char_length(original_filename) BETWEEN 1 AND 255),
    storage_path text NOT NULL UNIQUE,
    file_size bigint NOT NULL CHECK (file_size > 0),
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    status text NOT NULL DEFAULT 'pending_review'
        CHECK (status IN ('pending_review', 'published', 'superseded')),
    uploaded_by uuid NOT NULL REFERENCES auth.users(id),
    uploaded_at timestamptz NOT NULL DEFAULT now(),
    reviewed_by uuid REFERENCES auth.users(id),
    reviewed_at timestamptz,
    published_by uuid REFERENCES auth.users(id),
    published_at timestamptz,
    CHECK (
        (reviewed_by IS NULL AND reviewed_at IS NULL)
        OR
        (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
    ),
    CHECK (
        (status = 'pending_review' AND published_by IS NULL AND published_at IS NULL)
        OR
        (
            status IN ('published', 'superseded')
            AND reviewed_by IS NOT NULL
            AND reviewed_at IS NOT NULL
            AND published_by IS NOT NULL
            AND published_at IS NOT NULL
        )
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS publications_one_current_idx
    ON public.publications (status)
    WHERE status = 'published';

CREATE UNIQUE INDEX IF NOT EXISTS publications_active_sha256_idx
    ON public.publications (sha256)
    WHERE status IN ('pending_review', 'published');

INSERT INTO storage.buckets (
    id,
    name,
    public,
    file_size_limit,
    allowed_mime_types
)
VALUES (
    'kaithangu-notices',
    'kaithangu-notices',
    false,
    10485760,
    ARRAY['application/pdf']
)
ON CONFLICT (id) DO UPDATE
SET public = false,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

ALTER TABLE public.publications ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.publications FROM anon, authenticated;
GRANT ALL ON TABLE public.publications TO service_role;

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
        SELECT 1
        FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Staff access required'
            USING ERRCODE = '42501';
    END IF;

    PERFORM pg_advisory_xact_lock(hashtext('kaithangu-publication-publish'), 1);

    SELECT *
    INTO selected_publication
    FROM public.publications
    WHERE id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication not found'
            USING ERRCODE = 'P0002';
    END IF;

    IF selected_publication.status = 'published' THEN
        RETURN selected_publication;
    END IF;

    IF selected_publication.status <> 'pending_review' THEN
        RAISE EXCEPTION 'Publication is no longer awaiting review'
            USING ERRCODE = '23514';
    END IF;

    IF selected_publication.reviewed_by IS NULL OR selected_publication.reviewed_at IS NULL THEN
        RAISE EXCEPTION 'Publication review is required'
            USING ERRCODE = '23514';
    END IF;

    UPDATE public.publications
    SET status = 'superseded'
    WHERE status = 'published';

    UPDATE public.publications
    SET status = 'published',
        published_by = p_staff_id,
        published_at = now()
    WHERE id = p_publication_id
    RETURNING * INTO selected_publication;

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
        SELECT 1
        FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Staff access required'
            USING ERRCODE = '42501';
    END IF;

    SELECT *
    INTO selected_publication
    FROM public.publications
    WHERE id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication not found'
            USING ERRCODE = 'P0002';
    END IF;

    IF selected_publication.status <> 'pending_review' THEN
        RAISE EXCEPTION 'Publication is no longer awaiting review'
            USING ERRCODE = '23514';
    END IF;

    IF selected_publication.reviewed_by IS NULL THEN
        UPDATE public.publications
        SET reviewed_by = p_staff_id,
            reviewed_at = now()
        WHERE id = p_publication_id
        RETURNING * INTO selected_publication;
    END IF;

    RETURN selected_publication;
END;
$$;

REVOKE ALL ON FUNCTION public.publish_publication(uuid, uuid) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.review_publication(uuid, uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.publish_publication(uuid, uuid) TO service_role;
GRANT EXECUTE ON FUNCTION public.review_publication(uuid, uuid) TO service_role;
